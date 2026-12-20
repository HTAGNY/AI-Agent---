from nextstep.knowledge.retriever import search_sources
def test_first_job_sources():
    s=search_sources("premier emploi CV")
    assert s and any("francetravail" in x.url for x in s)


def test_domain_aliases_are_normalized():
    from nextstep.knowledge.retriever import allowed_source_ids
    assert {"francetravail_first_job", "francetravail_first_job_method"}.issubset(
        allowed_source_ids("insertion professionnelle et recherche de premier emploi ou alternance")
    )
    assert "france_services_support" in allowed_source_ids("démarches administratives en France")
