#pragma once

#include "duckdb/common/string.hpp"
#include "duckdb/common/unordered_map.hpp"

namespace duckdb {

//! Arabic to DuckDB, keyed by ArabicText::NormalizeWord. Generated from translations/*.tsv.
struct ArabicWords {
	static const unordered_map<string, string> &Keywords();
	static const unordered_map<string, string> &Functions();
	static const unordered_map<string, string> &Types();
	//! The other way around: the spelling that autocomplete offers for an English keyword
	static const unordered_map<string, string> &Suggestions();
};

} // namespace duckdb
