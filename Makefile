PROJ_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

# Configuration of extension
EXT_NAME=battadb
EXT_CONFIG=${PROJ_DIR}extension_config.cmake

# Without this the build counts as a development version, which a regular DuckDB release refuses to load
OVERRIDE_GIT_DESCRIBE?=v2.0.1

# Include the Makefile from extension-ci-tools
include extension-ci-tools/makefiles/duckdb_extension.Makefile
