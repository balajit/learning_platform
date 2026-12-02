"""Repository for document node images."""

from __future__ import annotations

import logging
from hashlib import sha256
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document_image import DocumentImageRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.models.book import AssetReferenceStatus, BookAssetReference
from learning_platform.models.document import DocumentNode, Figure

_LOG = logging.getLogger(__name__)


def _png_dims(data: bytes) -> tuple[int, int] | None:
    """Rendered pixel size from a PNG IHDR (stdlib-only, no PIL)."""
    try:
        import struct

        if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            w, h = struct.unpack(">II", data[16:24])
            return (w, h) if w > 0 and h > 0 else None
    except Exception:  # noqa: BLE001 — corrupt header means no dims
        pass
    return None


def stamp_figure_dims(content: Figure, data: bytes) -> None:
    """Stamp rendered pixel size + byte size onto a Figure node.

    The UI's decorative-image filter keys on rendered pixels (never
    PDF points): zeroed dims drop genuine small figures. Idempotent.
    """
    dims = _png_dims(data)
    if dims is not None:
        content.width = float(dims[0])
        content.height = float(dims[1])
    content.size_bytes = len(data)
    if not content.mimetype:
        content.mimetype = "image/png"
    if not content.format:
        content.format = "PNG"


def _walk_nodes(nodes: list[DocumentNode]):
    """Yield every node in the tree via depth-first traversal."""
    for node in nodes:
        yield node
        yield from _walk_nodes(node.children)


class DocumentImageRepository:
    """Persists and retrieves binary image data for Figure document nodes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_for_document(
        self,
        doc_id: UUID,
        nodes: list[DocumentNode],
    ) -> int:
        """Walk *nodes* and insert/update legacy, unscoped image rows.

        Returns the number of rows upserted.
        """
        count = 0
        for node in _walk_nodes(nodes):
            if not isinstance(node.content, Figure):
                continue
            figure = node.content
            if figure.image_base64 is None:
                continue

            existing = await self._find_legacy_by_node_id(doc_id, node.id)
            if existing is not None:
                existing.image_data = figure.image_base64
                existing.image_format = (figure.format or "PNG").upper()
                self._session.add(existing)
            else:
                row = DocumentImageRow(
                    document_id=doc_id,
                    node_id=node.id,
                    image_format=(figure.format or "PNG").upper(),
                    image_data=figure.image_base64,
                )
                self._session.add(row)

            count += 1

        if count:
            await self._session.flush()
            _LOG.debug(
                "DocumentImageRepository: upserted %d image row(s) for document %s",
                count,
                doc_id,
            )
        return count

    async def save_for_snapshot(
        self,
        doc_id: UUID,
        processing_run_id: UUID,
        source_snapshot_id: UUID,
        nodes: list[DocumentNode],
    ) -> int:
        """Append image bytes keyed by an exact canonical snapshot and node.

        A repeated identical image is idempotent. Different bytes or format
        for an already-stored snapshot/node pair are rejected, never replaced.
        The return value counts newly inserted rows.
        """
        snapshot_stmt = select(CanonicalSourceSnapshotRow.id).where(
            CanonicalSourceSnapshotRow.id == source_snapshot_id,
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
        )
        if (await self._session.execute(snapshot_stmt)).scalar_one_or_none() is None:
            raise ValueError(
                f"Snapshot {source_snapshot_id} does not belong to run {processing_run_id} "
                f"and document {doc_id}"
            )

        rows_to_insert: list[DocumentImageRow] = []
        requested_by_node: dict[UUID, tuple[str, bytes]] = {}
        for node in _walk_nodes(nodes):
            if not isinstance(node.content, Figure) or node.content.image_base64 is None:
                continue

            image_format = (node.content.format or "PNG").upper()
            image_data = bytes(node.content.image_base64)
            requested = (image_format, image_data)
            prior_request = requested_by_node.get(node.id)
            if prior_request is not None:
                if prior_request != requested:
                    raise ValueError(
                        "Conflicting images were supplied for snapshot/node pair "
                        f"{source_snapshot_id}/{node.id}"
                    )
                continue
            requested_by_node[node.id] = requested

            stmt = select(DocumentImageRow).where(
                DocumentImageRow.source_snapshot_id == source_snapshot_id,
                DocumentImageRow.node_id == node.id,
            )
            existing = (await self._session.execute(stmt)).scalar_one_or_none()
            if existing is not None:
                if (
                    existing.document_id != doc_id
                    or existing.processing_run_id != processing_run_id
                    or existing.image_format != image_format
                    or bytes(existing.image_data) != image_data
                ):
                    raise ValueError(
                        "A different image is already stored for snapshot/node pair "
                        f"{source_snapshot_id}/{node.id}"
                    )
                continue

            rows_to_insert.append(
                DocumentImageRow(
                    document_id=doc_id,
                    processing_run_id=processing_run_id,
                    source_snapshot_id=source_snapshot_id,
                    node_id=node.id,
                    image_format=image_format,
                    image_data=image_data,
                )
            )

        if rows_to_insert:
            self._session.add_all(rows_to_insert)
            await self._session.flush()
        return len(rows_to_insert)

    async def find_by_node_id(self, node_id: UUID) -> DocumentImageRow | None:
        """Return a legacy unscoped image for a node, or ``None``."""
        stmt = select(DocumentImageRow).where(
            DocumentImageRow.node_id == node_id,
            DocumentImageRow.processing_run_id.is_(None),
            DocumentImageRow.source_snapshot_id.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalars().first()

    async def find_current_by_node_id(
        self, doc_id: UUID, node_id: UUID
    ) -> DocumentImageRow | None:
        """Find a node image for the current run, falling back only for legacy docs.

        A current pointer must resolve through a valid run artifact and its exact
        canonical source snapshot. Missing or inconsistent run selection raises
        ``ValueError`` and never falls back to an unscoped legacy image.
        """
        pointer_stmt = select(DocumentCurrentRunRow).where(
            DocumentCurrentRunRow.document_id == doc_id
        )
        pointer = (await self._session.execute(pointer_stmt)).scalar_one_or_none()
        if pointer is None:
            run_exists_stmt = (
                select(DocumentProcessingRunRow.id)
                .where(DocumentProcessingRunRow.document_id == doc_id)
                .limit(1)
            )
            if (await self._session.execute(run_exists_stmt)).scalar_one_or_none() is not None:
                raise ValueError(
                    f"Document {doc_id} has processing-run history but no current-run pointer"
                )
            return await self._find_legacy_by_node_id(doc_id, node_id)

        run_stmt = select(DocumentProcessingRunRow).where(
            DocumentProcessingRunRow.document_id == doc_id,
            DocumentProcessingRunRow.id == pointer.processing_run_id,
        )
        run = (await self._session.execute(run_stmt)).scalar_one_or_none()
        if run is None:
            raise ValueError(f"Current pointer for document {doc_id} references a missing run")
        if run.status not in {"published", "legacy_snapshot"}:
            raise ValueError(
                f"Current pointer for document {doc_id} references run {run.id} "
                f"in invalid state {run.status}"
            )

        artifact_stmt = select(DocumentProcessingRunArtifactRow).where(
            DocumentProcessingRunArtifactRow.document_id == doc_id,
            DocumentProcessingRunArtifactRow.processing_run_id == run.id,
        )
        artifact = (await self._session.execute(artifact_stmt)).scalar_one_or_none()
        if artifact is None:
            raise ValueError(f"Current run {run.id} has no selected artifact")

        snapshot_stmt = select(CanonicalSourceSnapshotRow.id).where(
            CanonicalSourceSnapshotRow.id == artifact.canonical_source_snapshot_id,
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == run.id,
        )
        if (await self._session.execute(snapshot_stmt)).scalar_one_or_none() is None:
            raise ValueError(
                f"Artifact for current run {run.id} selects an invalid canonical source snapshot"
            )

        image_stmt = select(DocumentImageRow).where(
            DocumentImageRow.document_id == doc_id,
            DocumentImageRow.node_id == node_id,
            DocumentImageRow.processing_run_id == run.id,
            DocumentImageRow.source_snapshot_id == artifact.canonical_source_snapshot_id,
        )
        return (await self._session.execute(image_stmt)).scalar_one_or_none()

    async def _find_legacy_by_node_id(
        self, doc_id: UUID, node_id: UUID
    ) -> DocumentImageRow | None:
        stmt = select(DocumentImageRow).where(
            DocumentImageRow.document_id == doc_id,
            DocumentImageRow.node_id == node_id,
            DocumentImageRow.processing_run_id.is_(None),
            DocumentImageRow.source_snapshot_id.is_(None),
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def find_all_for_document(self, doc_id: UUID) -> dict[UUID, DocumentImageRow]:
        """Return a mapping of node_id → DocumentImageRow for all images in a document.

        Used to hydrate ``Figure.image_base64`` on document nodes loaded from the DB
        before passing them to the book assembler.
        """
        stmt = select(DocumentImageRow).where(
            DocumentImageRow.document_id == doc_id,
            DocumentImageRow.processing_run_id.is_(None),
            DocumentImageRow.source_snapshot_id.is_(None),
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return {row.node_id: row for row in rows}

    async def find_all_for_snapshot(
        self, source_snapshot_id: UUID
    ) -> dict[UUID, DocumentImageRow]:
        """Return image rows belonging only to the requested snapshot."""
        stmt = select(DocumentImageRow).where(
            DocumentImageRow.source_snapshot_id == source_snapshot_id
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return {row.node_id: row for row in rows}

    async def resolve_book_asset(
        self, document_id: UUID, asset: BookAssetReference
    ) -> DocumentImageRow:
        """Resolve an available Book asset through its exact immutable snapshot.

        Callers must authorize access to ``document_id`` before invoking this method.
        No external URI or caller-provided storage key participates in resolution.
        """
        if (
            asset.status != AssetReferenceStatus.AVAILABLE
            or asset.source_snapshot_id is None
            or asset.content_sha256 is None
        ):
            raise ValueError("Book asset is not an available snapshot-backed reference")

        snapshot_stmt = select(CanonicalSourceSnapshotRow.id).where(
            CanonicalSourceSnapshotRow.id == asset.source_snapshot_id,
            CanonicalSourceSnapshotRow.document_id == document_id,
        )
        snapshot_id = (await self._session.execute(snapshot_stmt)).scalar_one_or_none()
        if snapshot_id is None:
            raise ValueError("Book asset snapshot does not belong to the requested document")

        image_stmt = select(DocumentImageRow).where(
            DocumentImageRow.document_id == document_id,
            DocumentImageRow.source_snapshot_id == snapshot_id,
            DocumentImageRow.node_id == asset.source_node_id,
        )
        image = (await self._session.execute(image_stmt)).scalar_one_or_none()
        if image is None:
            raise ValueError("Book asset is missing from its exact source snapshot")
        if sha256(bytes(image.image_data)).hexdigest() != asset.content_sha256:
            raise ValueError("Book asset bytes do not match the recorded content digest")
        if asset.asset_id != f"sha256:{asset.content_sha256}":
            raise ValueError("Book asset identity does not match its content digest")
        return image

    async def find_all_for_run(
        self, doc_id: UUID, processing_run_id: UUID
    ) -> dict[UUID, DocumentImageRow]:
        """Return images for the exact snapshot staged by a document run."""
        snapshot_stmt = select(CanonicalSourceSnapshotRow.id).where(
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
        )
        snapshot_id = (await self._session.execute(snapshot_stmt)).scalar_one_or_none()
        if snapshot_id is None:
            return {}
        return await self.find_all_for_snapshot(snapshot_id)

    async def hydrate_document_images(self, doc_id: UUID, nodes: list[DocumentNode]) -> int:
        """Populate ``Figure.image_base64`` on all figure nodes from persisted image rows.

        This is the inverse of ``DocumentRepository._serialize_nodes`` — it restores
        the image bytes that were stripped before DB persistence so that the
        ``BookAssembler`` can produce populated ``ImageItem.data`` values.

        Returns the number of figure nodes hydrated.
        """
        image_map = await self.find_all_for_document(doc_id)
        return self._hydrate_image_map(doc_id, nodes, image_map)

    async def hydrate_snapshot_images(
        self, source_snapshot_id: UUID, nodes: list[DocumentNode]
    ) -> int:
        """Hydrate nodes only from image assets tied to this exact snapshot."""
        count, _ = await self.hydrate_snapshot_images_with_inventory(source_snapshot_id, nodes)
        return count

    async def hydrate_snapshot_images_with_inventory(
        self, source_snapshot_id: UUID, nodes: list[DocumentNode]
    ) -> tuple[int, frozenset[UUID]]:
        """Hydrate from one snapshot and return its persisted figure-node inventory."""
        image_map = await self.find_all_for_snapshot(source_snapshot_id)
        count = self._hydrate_image_map(source_snapshot_id, nodes, image_map)
        return count, frozenset(image_map)

    async def hydrate_run_images(
        self, doc_id: UUID, processing_run_id: UUID, nodes: list[DocumentNode]
    ) -> int:
        """Hydrate nodes only from the snapshot belonging to this exact run."""
        count, _ = await self.hydrate_run_images_with_inventory(doc_id, processing_run_id, nodes)
        return count

    async def hydrate_run_images_with_inventory(
        self, doc_id: UUID, processing_run_id: UUID, nodes: list[DocumentNode]
    ) -> tuple[int, frozenset[UUID]]:
        """Hydrate an exact run snapshot and return its persisted figure-node inventory."""
        image_map = await self.find_all_for_run(doc_id, processing_run_id)
        count = self._hydrate_image_map(doc_id, nodes, image_map)
        return count, frozenset(image_map)

    @staticmethod
    def _hydrate_image_map(
        log_identity: UUID,
        nodes: list[DocumentNode],
        image_map: dict[UUID, DocumentImageRow],
    ) -> int:
        if not image_map:
            return 0

        count = 0
        for node in _walk_nodes(nodes):
            if not isinstance(node.content, Figure):
                continue
            row = image_map.get(node.id)
            if row is None:
                continue
            # Assign raw bytes — ImageBytes validator accepts bytes directly
            node.content.image_base64 = row.image_data
            stamp_figure_dims(node.content, bytes(row.image_data))
            count += 1

        _LOG.debug(
            "DocumentImageRepository: hydrated %d figure node(s) for %s",
            count,
            log_identity,
        )
        return count
