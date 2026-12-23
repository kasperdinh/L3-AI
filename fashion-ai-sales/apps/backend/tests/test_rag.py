from __future__ import annotations

from app.rag.retriever import RAGRetriever


def test_rag_excludes_api_contract_and_indexes_docs() -> None:
    rag = RAGRetriever()
    assert len(rag.chunks) >= 10
    sources = {c.source for c in rag.chunks}
    assert "docs/return-warranty-policy.md" in sources
    assert "docs/shipping-faq.md" in sources
    assert "docs/api-contract.md" not in sources


def test_rag_retrieves_policy_with_citations() -> None:
    rag = RAGRetriever()
    res = rag.search("chính sách đổi trả trong bao nhiêu ngày?")
    assert res["abstain"] is False
    assert len(res["hits"]) >= 1
    assert res["hits"][0]["source"] == "docs/return-warranty-policy.md"

    # Without Vietnamese diacritics should still retrieve accurately
    res_no_accent = rag.search("cach bao quan ao linen giat nhu the nao")
    assert res_no_accent["abstain"] is False
    assert res_no_accent["hits"][0]["source"] == "docs/fabrics-and-care.md"


def test_rag_doc_type_filter_and_abstain() -> None:
    rag = RAGRetriever()
    promo = rag.search("mã giảm giá WELCOME10 freeship", doc_type="shipping_faq")
    assert promo["abstain"] is False
    assert promo["hits"][0]["source"] == "docs/shipping-faq.md"

    # Out-of-scope query must abstain rather than hallucinate
    unknown = rag.search("cửa hàng có dịch vụ thuê xe máy du lịch Đà Lạt không?")
    assert unknown["abstain"] is True
    assert unknown["hits"] == []
