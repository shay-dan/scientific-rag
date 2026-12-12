"""Synthetic fixtures with explicit identity expectations. Real replay is separate."""
from dataclasses import replace
import unittest

from identity import Claim, Identifier, Observation, Relation, digest, normalize, resolve

FIELDS = {"pubmed": "pubmed.article_ids", "pmc": "pmc.article_meta",
          "publisher": "publisher.record", "arxiv": "arxiv.entry"}


def obs(event, source, *ids, edition="publication", title="Shared study title", relations=()):
    return Observation(source, event, f"fixture:{event}", digest("snapshot", event), edition,
                       tuple(Claim(k, v, FIELDS[source]) for k, v in ids), relations, title)


class NormalizationTest(unittest.TestCase):
    def test_normalization_and_rejections(self):
        cases = [
            ("doi", " HTTPS://DOI.ORG/10.5555/A%28B%29%3B ", "10.5555/a(b);"),
            ("doi", "doi:10.5555/A;", "10.5555/a;"),
            ("doi", "https://doi.org.evil.test/10.5555/a", None),
            ("doi", "doi:10.5555/not valid", None),
            ("doi", "https://doi.org/10.5555/%00", None),
            ("pmid", "https://pubmed.ncbi.nlm.nih.gov/00042/?x=y", "42"),
            ("pmid", "PMID:０４２", None), ("pmid", "0", None), ("pmid", "PMC42", None),
            ("pmcid", "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC42/", "PMC42"),
            ("pmcid", "pmcid:pmc42", "PMC42"), ("pmcid", "42", None), ("pmcid", "PMC1v2", None),
            ("arxiv", "https://arxiv.org/pdf/2401.12345v2.pdf", "2401.12345v2"),
            ("arxiv", "arXiv:math.GT/0102034v1", "math.gt/0102034v1"),
            ("arxiv", "arXiv:2401.12345", "2401.12345"),
            ("arxiv", "arXiv:2401.1234v2", None), ("arxiv", "2400.12345v2", None),
            ("arxiv", "0704.0001v0", None), ("arxiv", "hep-th/9501000v1", None),
        ]
        for kind, value, expected in cases:
            with self.subTest(kind=kind, value=value):
                self.assertEqual(normalize(kind, value), Identifier(kind, expected) if expected else None)


class AdversarialIdentityTest(unittest.TestCase):
    def test_explicit_cross_source_aliases_and_transitivity(self):
        one = obs("pm", "pubmed", ("pmid", "1"), ("pmcid", "PMC9"))
        two = obs("pc", "pmc", ("pmcid", "PMC9"), ("doi", "10.5555/a"))
        three = obs("journal", "publisher", ("doi", "https://doi.org/10.5555/A"))
        decisions = resolve([one, two, three])
        self.assertEqual({d.key for d in decisions}, {Identifier("pmid", "1")})
        self.assertEqual({d.status for d in decisions}, {"resolved"})
        self.assertEqual([d.observation for d in decisions], [one, two, three])
        self.assertEqual(len({d.evidence for d in decisions}), 3)
        self.assertEqual({d.observation.event: d.key for d in resolve([three, one, two])},
                         {d.observation.event: d.key for d in decisions})

    def test_conflict_quarantines_whole_component_without_fuzzy_matching(self):
        one = obs("a", "pubmed", ("pmid", "1"), ("doi", "10.5555/a"))
        two = obs("b", "pubmed", ("pmid", "2"), ("doi", "10.5555/a"))
        third = obs("c", "publisher", ("doi", "10.5555/a"))
        fourth = obs("d", "pubmed", ("pmid", "3"))
        status = {d.observation.event: (d.status, d.key) for d in resolve([one, two, third, fourth])}
        self.assertEqual(status, {"a": ("conflict", None), "b": ("conflict", None),
                                  "c": ("conflict", None), "d": ("resolved", Identifier("pmid", "3"))})

    def test_same_anchor_conflicting_dois_and_pmcids_are_refused(self):
        one = obs("a", "pubmed", ("pmid", "1"), ("doi", "10.5555/a"), ("pmcid", "PMC6"))
        two = obs("b", "pubmed", ("pmid", "1"), ("doi", "10.5555/b"), ("pmcid", "PMC7"))
        self.assertEqual([d.status for d in resolve([one, two])], ["conflict", "conflict"])

    def test_untrusted_cited_claims_cannot_merge(self):
        one = obs("a", "pubmed", ("pmid", "1"))
        one = replace(one, claims=one.claims + (Claim("doi", "10.5555/cited", "pubmed.references"),))
        two = obs("b", "publisher", ("doi", "10.5555/cited"))
        decisions = resolve([one, two])
        self.assertNotEqual(decisions[0].key, decisions[1].key)
        self.assertEqual(decisions[0].observation.claims[-1].field, "pubmed.references")

    def test_same_title_missing_ids_and_bad_provenance_fail_closed(self):
        no_id = obs("na", "pubmed")
        malformed = obs("bad", "pubmed", ("pmid", "XYZ"))
        no_location = replace(obs("x", "pubmed", ("pmid", "2")), locator="")
        real = obs("y", "pubmed", ("pmid", "2"))
        self.assertEqual([d.status for d in resolve([no_id, malformed, no_location, real])],
                         ["unresolved", "unresolved", "unresolved", "resolved"])

    def test_preprint_editions_and_journal_link_stay_distinct(self):
        v1 = obs("v1", "arxiv", ("arxiv", "2401.12345v1"), edition="preprint")
        v2 = obs("v2", "arxiv", ("arxiv", "2401.12345v2"), edition="preprint", relations=(
            Relation("revises", "arxiv", "2401.12345v1", "arxiv.version_history"),
            Relation("published_as", "doi", "10.5555/j", "arxiv.journal_doi")))
        pub = obs("j", "publisher", ("doi", "10.5555/j"))
        unversioned = obs("base", "arxiv", ("arxiv", "2401.12345"), edition="preprint")
        archive_doi = obs("archive", "publisher", ("doi", "10.48550/arXiv.2401.12345"))
        results = resolve([v1, v2, pub, unversioned, archive_doi])
        self.assertEqual(len({d.key for d in results[:3]}), 3)
        self.assertEqual([d.status for d in results[3:]], ["unresolved", "unresolved"])
        self.assertEqual(results[1].observation.relations, v2.relations)

    def test_explicit_notice_does_not_replace_subject(self):
        paper = obs("article", "pubmed", ("pmid", "1"))
        correction = obs("correction", "pubmed", ("pmid", "2"), edition="notice",
                         relations=(Relation("corrects", "pmid", "1", "pubmed.comments_corrections"),))
        retraction = obs("notice", "pubmed", ("pmid", "3"), edition="notice",
                         relations=(Relation("retracts", "pmid", "1", "pubmed.comments_corrections"),))
        conflicts = replace(retraction, event="self_reference", claims=(Claim("pmid", "1", "pubmed.article_ids"),))
        unsupported = replace(retraction, event="forged", relations=(Relation("retracts", "pmid", "1", "title"),))
        results = resolve([paper, correction, retraction, conflicts, unsupported])
        self.assertEqual(len({d.key for d in results[:3]}), 3)
        self.assertEqual([d.status for d in results[3:]], ["unresolved", "unresolved"])

    def test_edition_type_clash_and_duplicate_observation_event(self):
        one = obs("a", "pubmed", ("pmid", "1"))
        two = replace(one, edition_kind="notice", event="b")
        self.assertEqual([d.status for d in resolve([one, two])], ["conflict", "conflict"])
        with self.assertRaisesRegex(ValueError, "duplicate_observation"):
            resolve([one, one])


if __name__ == "__main__":
    unittest.main()
