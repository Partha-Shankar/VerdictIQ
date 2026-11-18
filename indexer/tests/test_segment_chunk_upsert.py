"""Unit tests for segmenter, chunker, UUIDv5 point ID stability, PDF header stripping, and Qdrant contract."""

from __future__ import annotations

import uuid

from qdrant_client import models

from verdictiq_indexer.chunk import (
    MAX_CHUNK_CHARS,
    chunk_sections,
    make_point_id,
    split_text_with_overlap,
)
from verdictiq_indexer.download import JudgmentMetadata
from verdictiq_indexer.embed import DENSE_DIM, SparseVectorData
from verdictiq_indexer.entities import ExtractedEntities
from verdictiq_indexer.extract import clean_extracted_pages, is_header_or_footer_line
from verdictiq_indexer.segment import VALID_CHUNK_TYPES, SegmentedSection, segment_judgment
from verdictiq_indexer.upsert import (
    COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    REQUIRED_PAYLOAD_KEYS,
    SPARSE_VECTOR_NAME,
    PreparedChunkRecord,
    build_chunk_payload,
    ensure_collection,
    get_qdrant_client,
    upsert_prepared_chunks,
)


def test_header_footer_stripping() -> None:
    assert is_header_or_footer_line("552 SUPREME COURT REPORTS [2020] 4 S.C.R.")
    assert is_header_or_footer_line("[2020] 4 S.C.R. 553")
    assert is_header_or_footer_line("Page 12 of 45")
    assert is_header_or_footer_line("A")
    assert is_header_or_footer_line("H")
    assert not is_header_or_footer_line("The appellant filed an application under Section 438 CrPC.")

    pages = [
        "552 SUPREME COURT REPORTS [2020] 4 S.C.R.\nARUN SINGH v. STATE OF U.P.\nA\n1. Leave granted. The brief facts of the case are that an FIR was registered under Section 498A IPC.\n552",
        "553 SUPREME COURT REPORTS [2020] 4 S.C.R.\nARUN SINGH v. STATE OF U.P.\nB\n2. Learned counsel appearing for the appellant submitted that the ingredients of Section 498A are absent.\n553",
        "554 SUPREME COURT REPORTS [2020] 4 S.C.R.\nARUN SINGH v. STATE OF U.P.\nC\n3. We are of the considered view that the High Court erred. In the result, the appeal is allowed.\n554",
    ]
    cleaned = clean_extracted_pages(pages)
    assert "SUPREME COURT REPORTS" not in cleaned
    assert "Section 498A IPC" in cleaned
    assert "In the result, the appeal is allowed." in cleaned


def test_segmenter_roles_and_contract_types() -> None:
    sample_judgment = """
    SUSHILA AGGARWAL v. STATE (NCT OF DELHI)
    [2020] 2 S.C.R. 1
    Code of Criminal Procedure, 1973 – s. 438 – Grant of anticipatory bail – Held: Protection need not be time-bound.

    The Judgment of the Court was delivered by
    S. RAVINDRA BHAT, J.

    1. The brief facts of the case giving rise to this reference are that an FIR was registered alleging offences under Section 498A and Section 406 IPC. The appellant approached the High Court for anticipatory bail under Section 438 CrPC.

    2. The short question of law that arises for our consideration is whether the life of an anticipatory bail order under Section 438 CrPC should be artificially restricted to a fixed duration.

    3. Learned senior counsel appearing for the appellant submitted that Section 438 CrPC imposes no time limit on pre-arrest bail orders. Per contra, learned counsel for the State contended that unconditional protection may hamper investigation.

    4. Before examining the rival contentions, a bare perusal of Section 438 CrPC and the decision in Gurbaksh Singh Sibbia v. State of Punjab, (1980) 2 SCC 565 is necessary.

    5. We are of the considered view that the protection granted under Section 438 CrPC should ordinarily continue till the end of the trial. We therefore hold that anticipatory bail need not be time-bound.

    6. In the result, the appeal is allowed and the reference is answered accordingly. Pending application(s), if any, shall stand disposed of.
    """
    sections = segment_judgment(sample_judgment, headnote_text="CrPC s. 438 reference on anticipatory bail duration.")
    roles = [s.chunk_type for s in sections]
    for r in roles:
        assert r in VALID_CHUNK_TYPES

    assert "headnote" in roles
    assert "facts" in roles
    assert "issues" in roles
    assert "arguments" in roles
    assert "ratio" in roles
    assert "ruling" in roles


def test_c04b_ratio_precision_excludes_quotes_and_chronology() -> None:
    sample = """
    The Judgment of the Court was delivered by
    D.Y. CHANDRACHUD, J.

    1. On 28 September 2018, this Court set aside the order of the High Court and remanded the proceedings back to the NCDRC for fresh disposal.

    2. Learned counsel appearing for the appellant submitted that the builder delayed possession by five years.

    3. In paragraph 18 of Pioneer Urban Land v. Govindan Raghavan, this Court held as under:

    "18. We are of the considered view that a homebuyer cannot be compelled to wait indefinitely for possession of the flat allotted to him."

    4. A bare perusal of Section 18 of the RERA Act demonstrates that the remedies are concurrent.

    5. For the foregoing reasons, we hold that the homebuyers are entitled to refund with interest and the High Court was not justified in interfering.

    6. In the result, the appeal is allowed.
    """
    secs = segment_judgment(sample)
    role_by_snippet: dict[str, str] = {}
    for s in secs:
        if "On 28 September 2018, this Court set aside" in s.text:
            role_by_snippet["chronology"] = s.chunk_type
        if "Pioneer Urban Land" in s.text or "compelled to wait indefinitely" in s.text:
            role_by_snippet["quoted_precedent"] = s.chunk_type
        if "For the foregoing reasons, we hold" in s.text:
            role_by_snippet["court_holding"] = s.chunk_type

    assert role_by_snippet.get("chronology") == "facts"
    assert role_by_snippet.get("quoted_precedent") == "analysis"
    assert role_by_snippet.get("court_holding") == "ratio"


def test_chunker_max_length_and_mandatory_roles() -> None:
    long_facts = "The prosecution case in brief is that the complainant married the appellant in 2018. " * 45
    long_ratio = "We are of the considered opinion that mechanical arrest violates Article 21 of the Constitution. " * 45
    long_analysis = "A perusal of Section 438 CrPC demonstrates the legislative intent behind anticipatory bail. " * 60

    sections = [
        SegmentedSection(chunk_type="headnote", text="Editorial headnote summary."),
        SegmentedSection(chunk_type="facts", text=long_facts),
        SegmentedSection(chunk_type="analysis", text=long_analysis),
        SegmentedSection(chunk_type="ratio", text=long_ratio),
        SegmentedSection(chunk_type="ruling", text="In the result, the appeal is allowed."),
    ]

    all_chunks = chunk_sections("2020_INSC_106", sections, max_chars=MAX_CHUNK_CHARS, overlap=150)
    assert len(all_chunks) >= 6
    for ch in all_chunks:
        assert len(ch.text) <= MAX_CHUNK_CHARS
        assert ch.chunk_type in VALID_CHUNK_TYPES

    # Verify overlap splitting produces consecutive chunks when >1500 chars
    pieces = split_text_with_overlap(long_facts, max_chars=1500, overlap=150)
    assert len(pieces) >= 2
    assert all(len(p) <= 1500 for p in pieces)

    # Verify max_chunks_per_case always preserves mandatory FACTS and RATIO chunks
    capped_chunks = chunk_sections("2020_INSC_106", sections, max_chunks_per_case=3)
    assert len(capped_chunks) == 3
    capped_roles = {c.chunk_type for c in capped_chunks}
    assert "facts" in capped_roles
    assert "ratio" in capped_roles


def test_uuid5_point_id_stability() -> None:
    case_id = "2020_INSC_106"
    chunk_type = "ratio"
    chunk_index = 0

    pid1 = make_point_id(case_id, chunk_type, chunk_index)
    pid2 = make_point_id(case_id, chunk_type, chunk_index)
    expected = str(uuid.uuid5(uuid.NAMESPACE_URL, "2020_INSC_106|ratio|0"))

    assert pid1 == pid2 == expected
    assert make_point_id(case_id, "facts", 0) != pid1
    assert make_point_id(case_id, "ratio", 1) != pid1


def test_qdrant_collection_contract_and_idempotent_upsert() -> None:
    client = get_qdrant_client(mode="memory")
    ensure_collection(client, collection_name=COLLECTION_NAME, recreate=True)

    info = client.get_collection(COLLECTION_NAME)
    vectors_cfg = info.config.params.vectors
    assert isinstance(vectors_cfg, dict)
    assert DENSE_VECTOR_NAME in vectors_cfg
    assert vectors_cfg[DENSE_VECTOR_NAME].size == DENSE_DIM
    assert vectors_cfg[DENSE_VECTOR_NAME].distance == models.Distance.COSINE

    sparse_cfg = info.config.params.sparse_vectors
    assert sparse_cfg is not None and SPARSE_VECTOR_NAME in sparse_cfg
    assert sparse_cfg[SPARSE_VECTOR_NAME].modifier == models.Modifier.IDF

    quant_cfg = info.config.quantization_config or vectors_cfg[DENSE_VECTOR_NAME].quantization_config
    assert isinstance(quant_cfg, models.ScalarQuantization)
    assert quant_cfg.scalar.type == models.ScalarType.INT8

    meta = JudgmentMetadata(
        case_id="2020_INSC_106",
        title="SUSHILA AGGARWAL v. STATE (NCT OF DELHI)",
        petitioner="SUSHILA AGGARWAL",
        respondent="STATE (NCT OF DELHI)",
        court="Supreme Court of India",
        decision_date="2020-01-29",
        year=2020,
        citation="[2020] 2 S.C.R. 1",
        judges=["ARUN MISHRA", "INDIRA BANERJEE", "VINEET SARAN", "M.R. SHAH", "S. RAVINDRA BHAT"],
        bench_size=5,
        disposal="allowed",
        source_url="https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/tar/year=2020/english/english.tar#2020_2_1_131_EN.pdf",
    )
    entities = ExtractedEntities(
        provisions=["crpc:438", "ipc:498a"],
        precedents_cited=["Gurbaksh Singh Sibbia v. State of Punjab, (1980) 2 SCC 565"],
        judges=meta.judges,
        bench_size=5,
        disposal="allowed",
    )
    chunks = chunk_sections(
        meta.case_id,
        [SegmentedSection(chunk_type="ratio", text="Anticipatory bail under Section 438 CrPC need not be time-bound.")],
    )
    payload = build_chunk_payload(meta, entities, chunks[0])
    assert set(payload.keys()) == REQUIRED_PAYLOAD_KEYS

    rec = PreparedChunkRecord(point_id=chunks[0].point_id, chunk=chunks[0], payload=payload)
    dense_vec = [[1.0 / (DENSE_DIM**0.5)] * DENSE_DIM]
    sparse_vec = [SparseVectorData(indices=[10, 438], values=[1.5, 2.4])]

    # Upsert twice to verify idempotency of UUIDv5 point IDs
    upsert_prepared_chunks(client, [rec], dense_vec, sparse_vec, collection_name=COLLECTION_NAME)
    upsert_prepared_chunks(client, [rec], dense_vec, sparse_vec, collection_name=COLLECTION_NAME)

    assert client.count(COLLECTION_NAME, exact=True).count == 1
    client.close()
