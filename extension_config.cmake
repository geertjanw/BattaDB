# This file is included by DuckDB's build system. It specifies which extension to load

# Extension from this repo
duckdb_extension_load(battadb
    SOURCE_DIR ${CMAKE_CURRENT_LIST_DIR}
    LOAD_TESTS
)

# Build it into the DuckDB shell as well, so that it does not need to be loaded there
duckdb_extension_statically_link(battadb)

# Like the regular shell, support autocomplete
duckdb_extension_load(autocomplete)
duckdb_extension_statically_link(autocomplete)
