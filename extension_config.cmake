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

# Let the shell colour the keywords of the active dialect, and end a statement on the Arabic semicolon as well
set(BATTADB_PATCH "${CMAKE_CURRENT_LIST_DIR}/patches/shell.patch")
find_package(Git QUIET)
if(GIT_FOUND)
    execute_process(
        COMMAND ${GIT_EXECUTABLE} apply --reverse --check --ignore-whitespace "${BATTADB_PATCH}"
        WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        RESULT_VARIABLE BATTADB_PATCH_MISSING
        OUTPUT_QUIET ERROR_QUIET
    )
    if(BATTADB_PATCH_MISSING)
        execute_process(
            COMMAND ${GIT_EXECUTABLE} apply --ignore-whitespace "${BATTADB_PATCH}"
            WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
            RESULT_VARIABLE BATTADB_PATCH_FAILED
        )
        if(BATTADB_PATCH_FAILED)
            message(WARNING "Could not apply ${BATTADB_PATCH}: the shell will not support Arabic colours and semicolons")
        endif()
    endif()
endif()
