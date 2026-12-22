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

# Adapt the shell to right-to-left text, and let it colour the keywords of the active dialect. The patch is applied to the
# duckdb folder. A copy is kept there, so that a newer version of the patch can replace it.
set(BATTADB_PATCH "${CMAKE_CURRENT_LIST_DIR}/patches/shell.patch")
set(BATTADB_APPLIED_PATCH "${CMAKE_CURRENT_LIST_DIR}/patches/.applied.patch")
find_package(Git QUIET)
function(battadb_git_apply RESULT)
    execute_process(
        COMMAND ${GIT_EXECUTABLE} apply --ignore-whitespace ${ARGN}
        WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        RESULT_VARIABLE STATUS
        OUTPUT_QUIET ERROR_QUIET
    )
    if(STATUS EQUAL 0)
        set(${RESULT} TRUE PARENT_SCOPE)
    else()
        set(${RESULT} FALSE PARENT_SCOPE)
    endif()
endfunction()
if(GIT_FOUND)
    battadb_git_apply(BATTADB_PATCH_PRESENT --reverse --check "${BATTADB_PATCH}")
    if(NOT BATTADB_PATCH_PRESENT)
        if(EXISTS "${BATTADB_APPLIED_PATCH}")
            battadb_git_apply(BATTADB_OLD_PATCH_REMOVED --reverse "${BATTADB_APPLIED_PATCH}")
        endif()
        battadb_git_apply(BATTADB_PATCH_PRESENT "${BATTADB_PATCH}")
    endif()
    if(BATTADB_PATCH_PRESENT)
        configure_file("${BATTADB_PATCH}" "${BATTADB_APPLIED_PATCH}" COPYONLY)
    else()
        message(WARNING "Could not apply ${BATTADB_PATCH}, so the shell will lack its support for Arabic. "
                        "To start afresh, run: git -C duckdb checkout . && git -C duckdb clean -fd tools/shell")
    endif()
endif()
