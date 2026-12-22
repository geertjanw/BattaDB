#include "arabic_text.hpp"

#include "duckdb/common/string_util.hpp"

namespace duckdb {

//! Decodes one code point; malformed input is passed through one byte at a time
static uint32_t Decode(const string &s, idx_t pos, idx_t &len) {
	auto byte = [&](idx_t i) {
		return static_cast<uint32_t>(static_cast<uint8_t>(s[i]));
	};
	auto c = byte(pos);
	len = 1;
	if (c >= 0xC2 && c < 0xE0 && pos + 1 < s.size()) {
		len = 2;
		return ((c & 0x1F) << 6) | (byte(pos + 1) & 0x3F);
	}
	if (c >= 0xE0 && c < 0xF0 && pos + 2 < s.size()) {
		len = 3;
		return ((c & 0x0F) << 12) | ((byte(pos + 1) & 0x3F) << 6) | (byte(pos + 2) & 0x3F);
	}
	return c;
}

static bool IsDirectionMark(uint32_t cp) {
	return cp == 0x200E || cp == 0x200F || cp == 0x061C || (cp >= 0x202A && cp <= 0x202E) ||
	       (cp >= 0x2066 && cp <= 0x2069);
}

string ArabicText::NormalizeWord(const string &text) {
	string result;
	result.reserve(text.size());
	idx_t len;
	for (idx_t i = 0; i < text.size(); i += len) {
		auto cp = Decode(text, i, len);
		if ((cp >= 0x064B && cp <= 0x0652) || cp == 0x0670 || cp == 0x0640 || IsDirectionMark(cp)) {
			continue;
		}
		switch (cp) {
		case 0x0622: // آ
		case 0x0623: // أ
		case 0x0625: // إ
		case 0x0671: // ٱ
			result += "\xD8\xA7";
			break;
		case 0x0649: // ى
			result += "\xD9\x8A";
			break;
		case 0x0629: // ة
			result += "\xD9\x87";
			break;
		default:
			if (len == 1) {
				result += StringUtil::CharacterToLower(text[i]);
			} else {
				result.append(text, i, len);
			}
		}
	}
	return result;
}

static bool ArabicDigit(uint32_t cp, char &digit) {
	if (cp >= 0x0660 && cp <= 0x0669) {
		digit = static_cast<char>('0' + (cp - 0x0660));
		return true;
	}
	if (cp >= 0x06F0 && cp <= 0x06F9) {
		digit = static_cast<char>('0' + (cp - 0x06F0));
		return true;
	}
	return false;
}

//! Returns the end of a quoted string, quoted identifier, comment or dollar-quoted string starting at pos (or pos)
static idx_t SkipLiteral(const string &q, idx_t pos) {
	auto c = q[pos];
	if (c == '\'' || c == '"' || c == '`') {
		const bool escapes = c == '\'' && pos > 0 && (q[pos - 1] == 'e' || q[pos - 1] == 'E');
		for (idx_t i = pos + 1; i < q.size(); i++) {
			if (escapes && q[i] == '\\') {
				i++;
			} else if (q[i] == c) {
				// a doubled quote simply starts the next literal
				return i + 1;
			}
		}
		return q.size();
	}
	if (q.compare(pos, 2, "--") == 0) {
		auto end = q.find_first_of("\r\n", pos);
		return end == string::npos ? q.size() : end;
	}
	if (q.compare(pos, 2, "/*") == 0) {
		idx_t depth = 1;
		idx_t i = pos + 2;
		while (i < q.size() && depth > 0) {
			if (q.compare(i, 2, "/*") == 0) {
				depth++;
				i += 2;
			} else if (q.compare(i, 2, "*/") == 0) {
				depth--;
				i += 2;
			} else {
				i++;
			}
		}
		return MinValue<idx_t>(i, q.size());
	}
	if (c == '$') {
		auto tag_end = pos + 1;
		while (tag_end < q.size() && (StringUtil::CharacterIsAlphaNumeric(q[tag_end]) || q[tag_end] == '_' ||
		                              static_cast<uint8_t>(q[tag_end]) >= 0x80)) {
			tag_end++;
		}
		if (tag_end < q.size() && q[tag_end] == '$' && !StringUtil::CharacterIsDigit(q[pos + 1])) {
			auto tag = q.substr(pos, tag_end - pos + 1);
			auto end = q.find(tag, tag_end + 1);
			return end == string::npos ? q.size() : end + tag.size();
		}
	}
	return pos;
}

bool ArabicText::IsASCII(const string &text) {
	for (auto c : text) {
		if (static_cast<uint8_t>(c) >= 0x80) {
			return false;
		}
	}
	return true;
}

string ArabicText::RemoveDirectionMarks(const string &text) {
	string result;
	idx_t len;
	for (idx_t i = 0; i < text.size(); i += len) {
		if (!IsDirectionMark(Decode(text, i, len))) {
			result.append(text, i, len);
		}
	}
	return result;
}

//! The ASCII equivalent of Arabic punctuation, or 0
static char ArabicPunctuation(uint32_t cp) {
	switch (cp) {
	case 0x060C: // ،
		return ',';
	case 0x061B: // ؛
		return ';';
	case 0x061F: // ؟
		return '?';
	case 0x066A: // ٪
		return '%';
	default:
		return 0;
	}
}

NormalizedQuery ArabicText::NormalizeQuery(const string &query) {
	NormalizedQuery result;
	auto copy = [&](idx_t pos, idx_t len) {
		result.text.append(query, pos, len);
		for (idx_t i = 0; i < len; i++) {
			result.offsets.push_back(pos + i);
		}
	};
	auto replace = [&](idx_t pos, char c) {
		result.text += c;
		result.offsets.push_back(pos);
	};
	bool in_word = false;
	bool in_number = false;
	idx_t len;
	for (idx_t i = 0; i < query.size(); i += len) {
		auto literal_end = SkipLiteral(query, i);
		if (literal_end != i) {
			len = literal_end - i;
			copy(i, len);
			in_word = in_number = false;
			continue;
		}
		auto cp = Decode(query, i, len);
		if (IsDirectionMark(cp)) {
			continue;
		}
		char digit;
		if (!in_word && ArabicDigit(cp, digit)) {
			// digits that are part of a name (جدول٢) are left alone
			replace(i, digit);
			in_number = true;
		} else if (in_number && cp == 0x066B) { // ٫ decimal separator
			replace(i, '.');
		} else if (in_number && cp == 0x066C) { // ٬ thousands separator
			replace(i, '_');
		} else if (auto punctuation = ArabicPunctuation(cp)) {
			replace(i, punctuation);
			in_word = in_number = false;
		} else {
			copy(i, len);
			const bool ascii_digit = len == 1 && StringUtil::CharacterIsDigit(query[i]);
			const bool decimal_point = in_number && query[i] == '.';
			in_number = !in_word && (ascii_digit || decimal_point);
			in_word = !in_number && (len > 1 || StringUtil::CharacterIsAlphaNumeric(query[i]) || query[i] == '_');
		}
	}
	result.offsets.push_back(query.size());
	return result;
}

} // namespace duckdb
