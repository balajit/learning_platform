import asyncio
import re
from typing import Any, Literal

import networkx as nx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.agentic_ops.reporting.mcp_reporting_model import (
    DataRow,
    TableData,
    TraversalConfig,
    TraversalSuccessResponse,
)


class FullTreeTriageReportingService:
    def __init__(self):
        # 👈 No session saved to self! Reusable server instance.
        # Lazy import: SQLMetadataManager lives in mcp_server; importing it at
        # module load would pull in mcp_server/__init__ → reporting_server,
        # which imports reporting.graph_reporting_service (circular).
        from learning_platform.agentic_ops.mcp_server.sql_metadata_gen import (
            SQLMetadataManager,
        )

        self.metadata_manager = SQLMetadataManager()
        self.graph: nx.DiGraph | None = None

    async def boot_up(self, session: AsyncSession):
        """Builds graph layout once per server lifetime."""
        self.graph = await self.metadata_manager.get_schema_graph(session)

    async def fetch_full_tree_context(
        self,
        session: AsyncSession,  # 👈 Dynamic session injected per call
        start_table: str,
        start_ids: list[Any],
        config: TraversalConfig | None = None,
    ) -> dict[str, Any]:
        if self.graph is None:
            raise RuntimeError(
                "Service graph has not been loaded. Run await boot_up(session) first."
            )

        run_config = config or TraversalConfig()

        if not self.graph.has_node(start_table):
            raise ValueError(f"Table '{start_table}' does not exist in the metadata graph.")

        print(
            f"🚀 [PARALLEL] Initiating concurrent bidirectional tree crawl from '{start_table}'..."
        )

        upstream_task = self._sweep_direction(session, start_table, start_ids, "up", run_config)
        downstream_task = self._sweep_direction(
            session, start_table, start_ids, "down", run_config
        )

        upstream_records, downstream_records = await asyncio.gather(upstream_task, downstream_task)

        print("✅ [PARALLEL] Bidirectional sweep completed successfully.")

        response_model = TraversalSuccessResponse(
            start_node=start_table,
            initial_ids=start_ids,
            upstream_data=upstream_records,
            downstream_data=downstream_records,
        )
        return response_model.model_dump()

    async def _sweep_direction(
        self,
        session: AsyncSession,
        start_table: str,
        start_ids: list[Any],
        direction: Literal["up", "down"],
        config: TraversalConfig,
    ) -> dict[str, TableData]:
        collected_tree_data: dict[str, TableData] = {}
        queue = [(start_table, (config.default_initial_column,), start_ids, 0)]
        visited_nodes: set[str] = set()

        while queue:
            current_table, filter_columns, filter_values, depth = queue.pop(0)
            display_column = self._display_columns(filter_columns)

            if current_table in visited_nodes:
                continue

            if config.max_depth is not None and depth > config.max_depth:
                collected_tree_data[current_table] = TableData(
                    name=current_table,
                    trace_status="skipped_by_config",
                    queried_with_column=display_column,
                    queried_with_values=filter_values,
                )
                continue
            if config.block_list and current_table in config.block_list:
                collected_tree_data[current_table] = TableData(
                    name=current_table,
                    trace_status="skipped_by_config",
                    queried_with_column=display_column,
                    queried_with_values=filter_values,
                )
                continue
            if (
                config.allow_list
                and current_table not in config.allow_list
                and current_table != start_table
            ):
                collected_tree_data[current_table] = TableData(
                    name=current_table,
                    trace_status="skipped_by_config",
                    queried_with_column=display_column,
                    queried_with_values=filter_values,
                )
                continue

            visited_nodes.add(current_table)

            if not filter_values:
                collected_tree_data[current_table] = TableData(
                    name=current_table,
                    trace_status="empty_data",
                    queried_with_column=display_column,
                    queried_with_values=[],
                )
                next_vals = []
            else:
                print(f"🔍 [ASYNC {direction.upper()} - Depth {depth}] Querying '{current_table}'")
                table_model = await self._execute_dynamic_query_to_model(
                    session, current_table, filter_columns, filter_values
                )
                collected_tree_data[current_table] = table_model
                next_vals = "extracted" if table_model.trace_status == "populated" else []

            if direction == "down":
                neighbors = list(self.graph.successors(current_table))
                for neighbor in neighbors:
                    if neighbor not in visited_nodes:
                        edge_data = self.graph.get_edge_data(current_table, neighbor)
                        if next_vals == "extracted":
                            current_model = collected_tree_data[current_table]
                            parent_columns = self._columns(edge_data["parent_pk"])
                            child_vals = self._edge_values(current_model.data, parent_columns)
                        else:
                            child_vals = []
                        queue.append(
                            (
                                neighbor,
                                self._columns(edge_data["child_fk"]),
                                child_vals,
                                depth + 1,
                            )
                        )
            else:
                neighbors = list(self.graph.predecessors(current_table))
                for neighbor in neighbors:
                    if neighbor not in visited_nodes:
                        edge_data = self.graph.get_edge_data(neighbor, current_table)
                        if next_vals == "extracted":
                            current_model = collected_tree_data[current_table]
                            child_columns = self._columns(edge_data["child_fk"])
                            parent_vals = self._edge_values(current_model.data, child_columns)
                        else:
                            parent_vals = []
                        queue.append(
                            (
                                neighbor,
                                self._columns(edge_data["parent_pk"]),
                                parent_vals,
                                depth + 1,
                            )
                        )

        return collected_tree_data

    async def _execute_dynamic_query_to_model(
        self, session: AsyncSession, table: str, cols: tuple[str, ...], vals: list[Any]
    ) -> TableData:
        # Allow-list validation + quoting to prevent SQL injection
        _ident_re = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
        if not _ident_re.match(table) or not cols or any(not _ident_re.match(col) for col in cols):
            raise ValueError(f"Invalid identifier: table={table!r} cols={cols!r}")
        normalized_values = self._normalize_filter_values(cols, vals)
        display_column = self._display_columns(cols)
        param_map: dict[str, Any] = {}
        if len(cols) == 1:
            bind_names = [f"val_{idx}" for idx in range(len(normalized_values))]
            placeholders = ", ".join(f":{name}" for name in bind_names)
            raw_query = f'SELECT * FROM "{table}" WHERE "{cols[0]}" IN ({placeholders})'
            param_map.update(
                {
                    name: self._safe_value(values[0])
                    for name, values in zip(bind_names, normalized_values)
                }
            )
        else:
            predicates: list[str] = []
            for row_index, values in enumerate(normalized_values):
                terms: list[str] = []
                for column_index, (column, value) in enumerate(zip(cols, values)):
                    bind_name = f"val_{row_index}_{column_index}"
                    terms.append(f'"{column}" = :{bind_name}')
                    param_map[bind_name] = self._safe_value(value)
                predicates.append("(" + " AND ".join(terms) + ")")
            raw_query = f'SELECT * FROM "{table}" WHERE ' + " OR ".join(predicates)

        columns: list[str] = []

        try:
            result = await session.execute(text(raw_query), param_map)
            columns = list(result.keys())
            raw_rows = result.fetchall()

            if not raw_rows:
                return TableData(
                    name=table,
                    trace_status="empty_data",
                    queried_with_column=display_column,
                    queried_with_values=vals,
                    labels=columns,
                )

            rows_collection = [DataRow(row_data=dict(zip(columns, row))) for row in raw_rows]

            return TableData(
                name=table,
                trace_status="populated",
                queried_with_column=display_column,
                queried_with_values=vals,
                row_count=len(rows_collection),
                labels=columns,
                data=rows_collection,
            )

        except Exception as driver_err:
            print(
                f"⚠️ [{table.upper()}] Query mismatch detected ({driver_err}). Marking branch node tracker as empty."
            )
            return TableData(
                name=table,
                trace_status="empty_data",
                queried_with_column=display_column,
                queried_with_values=vals,
                labels=columns,
                row_count=0,
                data=[],
            )

    @staticmethod
    def _columns(value: str | list[str]) -> tuple[str, ...]:
        return (value,) if isinstance(value, str) else tuple(value)

    @staticmethod
    def _display_columns(columns: tuple[str, ...]) -> str:
        return columns[0] if len(columns) == 1 else ",".join(columns)

    @staticmethod
    def _safe_value(value: Any) -> Any:
        return value if isinstance(value, (str, int, float)) else str(value)

    @classmethod
    def _normalize_filter_values(
        cls, columns: tuple[str, ...], values: list[Any]
    ) -> list[tuple[Any, ...]]:
        normalized: list[tuple[Any, ...]] = []
        for value in values:
            if len(columns) == 1:
                row = (value[0],) if isinstance(value, (tuple, list)) else (value,)
            elif isinstance(value, (tuple, list)) and len(value) == len(columns):
                row = tuple(value)
            else:
                raise ValueError(
                    f"Expected {len(columns)} filter values for composite key {columns!r}"
                )
            normalized.append(tuple(cls._safe_value(item) for item in row))
        return normalized

    @classmethod
    def _edge_values(cls, rows: list[DataRow], columns: tuple[str, ...]) -> list[Any]:
        values: set[tuple[Any, ...]] = set()
        for row in rows:
            composite = tuple(row.get(column) for column in columns)
            if any(value is None for value in composite):
                continue
            values.add(tuple(cls._safe_value(value) for value in composite))
        if len(columns) == 1:
            return [value[0] for value in values]
        return list(values)
