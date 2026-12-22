#pragma once

#include "duckdb/common/string.hpp"
#include "duckdb/common/vector.hpp"

namespace duckdb {

//! A query with Arabic punctuation and digits replaced, and where each of its bytes came from
struct NormalizedQuery {
	string text;
	//! offsets[i] is the position of text[i] in the original query; one extra entry marks the end
	vector<idx_t> offsets;
};

struct ArabicText {
	//! Folds the spelling differences people do not type consistently, so that keywords match either way:
	//! drops tashkeel and tatweel, أ إ آ ٱ -> ا, ى -> ي, ة -> ه.
	static string NormalizeWord(const string &text);
	//! Removes the invisible marks that control text direction
	static string RemoveDirectionMarks(const string &text);
	//! Outside of strings, quoted identifiers and comments: maps ، ؛ ؟ ٪ and Arabic-Indic digits in numbers to their
	//! ASCII equivalents, and removes direction marks.
	static NormalizedQuery NormalizeQuery(const string &query);
	//! Whether there is anything but ASCII in the text
	static bool IsASCII(const string &text);
};

} // namespace duckdb
