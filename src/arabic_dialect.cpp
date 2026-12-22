#include "arabic_dialect.hpp"

#include "arabic_text.hpp"
#include "arabic_words.hpp"
#include "duckdb/common/exception.hpp"
#include "duckdb/parser/peg/matcher_factory.hpp"
#include "duckdb/parser/peg/parsed_grammar.hpp"
#include "duckdb/parser/peg/tokenizer/tokenizer.hpp"
#include "duckdb/parser/peg/transformer/parse_result.hpp"

namespace duckdb {

//! Returns the translation of a word, or nullptr
static optional_ptr<const string> Translate(const unordered_map<string, string> &words, const string &word) {
	if (word.empty() || ArabicText::IsASCII(word)) {
		return nullptr;
	}
	auto entry = words.find(ArabicText::NormalizeWord(word));
	return entry == words.end() ? nullptr : &entry->second;
}

//===--------------------------------------------------------------------===//
// Tokenizer
//===--------------------------------------------------------------------===//
//! Receives the tokens of the normalized query and passes them on with their position in the original query
class NormalizedTokenizerBehavior : public TokenizerBehavior {
public:
	NormalizedTokenizerBehavior(const NormalizedQuery &query_p, TokenizerBehavior &target_p)
	    : TokenizerBehavior(query_p.text), query(query_p), target(target_p) {
	}

	void PushToken(idx_t start, idx_t end, TokenType type, bool unterminated) override {
		Flush();
		auto count = target.tokens.size();
		target.PushToken(query.offsets[start], query.offsets[end], type, unterminated);
		if (target.tokens.size() > count) {
			target.tokens.back().text = sql.substr(start, end - start);
		}
	}

	void OnStatementEnd(idx_t pos) override {
		Flush();
		target.OnStatementEnd(query.offsets[pos]);
	}

	void OnLastToken(const Tokenizer &tokenizer, TokenizeState state, string last_word, idx_t last_pos) override {
		Flush();
		auto count = target.tokens.size();
		target.OnLastToken(tokenizer, state, std::move(last_word), query.offsets[last_pos]);
		if (target.tokens.size() > count) {
			target.tokens.back().length = target.sql.size() - query.offsets[last_pos];
		}
	}

	TokenType GetTerminator() const override {
		return target.GetTerminator();
	}

	//! The tokenizer adds single-character tokens to the vector directly
	void Flush() {
		for (auto &token : tokens) {
			auto end = query.offsets[token.offset + token.length];
			token.offset = query.offsets[token.offset];
			token.length = end - token.offset;
			target.tokens.push_back(std::move(token));
		}
		tokens.clear();
	}

private:
	const NormalizedQuery &query;
	TokenizerBehavior &target;
};

class ArabicTokenizer : public Tokenizer {
public:
	explicit ArabicTokenizer(const PEGKeywordHelper &keyword_helper) : Tokenizer(keyword_helper) {
	}

	bool TokenizeInput(TokenizerBehavior &behavior) const override {
		if (ArabicText::IsASCII(behavior.sql)) {
			return Tokenizer::TokenizeInput(behavior);
		}
		auto query = ArabicText::NormalizeQuery(behavior.sql);
		NormalizedTokenizerBehavior normalized(query, behavior);
		auto result = Tokenizer::TokenizeInput(normalized);
		normalized.Flush();
		TranslateKeywords(behavior.tokens);
		return result;
	}

private:
	static bool Is(const vector<MatcherToken> &tokens, idx_t index, const char *keyword) {
		return index < tokens.size() && tokens[index].type == TokenType::KEYWORD &&
		       StringUtil::CIEquals(tokens[index].text, keyword);
	}

	static bool IsAny(const vector<MatcherToken> &tokens, idx_t index, const vector<const char *> &keywords) {
		for (auto keyword : keywords) {
			if (Is(tokens, index, keyword)) {
				return true;
			}
		}
		return false;
	}

	void TranslateKeywords(vector<MatcherToken> &tokens) const {
		vector<bool> translated(tokens.size(), false);
		for (idx_t i = 0; i < tokens.size(); i++) {
			auto &token = tokens[i];
			if (token.type != TokenType::KEYWORD && token.type != TokenType::IDENTIFIER) {
				continue;
			}
			// quoted identifiers are never found, since the quotes are part of the text
			auto keyword = Translate(ArabicWords::Keywords(), token.text);
			if (keyword) {
				translated[i] = true;
				token.text = *keyword;
				token.type = keyword_helper.IsKeyword(token.text) ? TokenType::KEYWORD : TokenType::IDENTIFIER;
			}
		}
		for (idx_t i = 0; i < tokens.size(); i++) {
			if (translated[i]) {
				ApplyWordOrder(tokens, i);
			}
		}
	}

	//! Arabic puts the noun first; move it to where the grammar expects it. Tokens keep their position in the query.
	static void ApplyWordOrder(vector<MatcherToken> &tokens, idx_t i) {
		if (Is(tokens, i, "IN")) {
			// في is both IN and INTO: أدخل في، أدخل أو استبدل في، ادمج في
			if (i > 0 && (IsAny(tokens, i - 1, {"INSERT", "MERGE"}) ||
			              (i > 2 && Is(tokens, i - 2, "OR") && Is(tokens, i - 3, "INSERT")))) {
				tokens[i].text = "INTO";
			}
		} else if (Is(tokens, i, "KEY")) {
			// مفتاح أساسي، مفتاح أجنبي
			if (IsAny(tokens, i + 1, {"PRIMARY", "FOREIGN"})) {
				std::swap(tokens[i], tokens[i + 1]);
			}
		} else if (Is(tokens, i, "ROW")) {
			// الصف الحالي
			if (i > 0 && Is(tokens, i + 1, "CURRENT") &&
			    IsAny(tokens, i - 1, {"BETWEEN", "AND", "ROWS", "RANGE", "GROUPS", "EXCLUDE"})) {
				std::swap(tokens[i], tokens[i + 1]);
			}
		} else if (Is(tokens, i, "JOIN")) {
			// اربط يسار، اربط كامل خارجي. None of these words can be the name of a table
			while (IsAny(tokens, i + 1,
			             {"ASOF", "NATURAL", "POSITIONAL", "CROSS", "LEFT", "RIGHT", "FULL", "INNER", "OUTER", "SEMI",
			              "ANTI"})) {
				std::swap(tokens[i], tokens[i + 1]);
				i++;
			}
		}
	}
};

//===--------------------------------------------------------------------===//
// Matchers
//===--------------------------------------------------------------------===//
//! If a token is a translated keyword, returns the word as the user typed it. Returns an empty string otherwise.
static string GetOriginalWord(const MatcherToken &token, optional_ptr<const string> source) {
	if (!source || token.offset + token.length > source->size()) {
		return string();
	}
	auto word = ArabicText::RemoveDirectionMarks(source->substr(token.offset, token.length));
	if (word == token.text || !Translate(ArabicWords::Keywords(), word)) {
		return string();
	}
	return word;
}

//! Matches an English keyword; when it is used as a name after all, the name is what the user typed
class ArabicKeywordMatcher final : public KeywordMatcher {
public:
	ArabicKeywordMatcher(const string &keyword, const KeywordInfo &info_p, const PEGKeywordHelper &helper)
	    : KeywordMatcher(keyword, info_p, helper), suggestion_info(info_p) {
		auto entry = ArabicWords::Suggestions().find(keyword);
		if (entry != ArabicWords::Suggestions().end()) {
			suggestion = entry->second;
		}
	}

	MatcherResult MatchAtomic(MatchState &state) const override {
		// matching moves the iterator, but the token stays where it is
		auto token = state.token_iterator.Current();
		auto result = KeywordMatcher::MatchAtomic(state);
		if (result.HasParseResult()) {
			auto original = GetOriginalWord(*token, state.token_iterator.Source());
			if (!original.empty()) {
				result.GetParseResult()->Cast<KeywordParseResult>().keyword = std::move(original);
			}
		}
		return result;
	}

	optional_idx GetDispatchLiteral(const GrammarLiteralTable &table) const override {
		if (literal_table.get() != &table || !literal_info.LiteralId()) {
			return optional_idx();
		}
		return optional_idx(literal_info.LiteralId());
	}

	SuggestionType AddSuggestionInternal(MatchState &state) const override {
		if (!suggestion.empty()) {
			AutoCompleteCandidate candidate(suggestion, SuggestionState::SUGGEST_KEYWORD, suggestion_info.score_bonus,
			                                CandidateType::KEYWORD);
			candidate.extra_char = suggestion_info.extra_char;
			state.AddSuggestion(MatcherSuggestion(std::move(candidate)));
		}
		return KeywordMatcher::AddSuggestionInternal(state);
	}

private:
	const KeywordInfo suggestion_info;
	string suggestion;
};

//! Wraps one of DuckDB's identifier matchers to restore names that were translated as keywords
class ArabicNameMatcher final : public AtomicMatcher {
public:
	ArabicNameMatcher(unique_ptr<Matcher> inner_p, optional_ptr<const unordered_map<string, string>> built_in_names_p)
	    : AtomicMatcher(inner_p->Type()), inner(std::move(inner_p)), built_in_names(built_in_names_p) {
	}

	MatcherResult MatchAtomic(MatchState &state) const override {
		auto token = state.token_iterator.Current();
		auto result = Inner().MatchAtomic(state);
		if (!result.HasParseResult() || result.GetParseResult()->type != ParseResultType::IDENTIFIER ||
		    token->text[0] == '"' || token->text[0] == '`') {
			return result;
		}
		auto original = GetOriginalWord(*token, state.token_iterator.Source());
		auto &identifier = result.GetParseResult()->Cast<IdentifierParseResult>().identifier;
		if (!original.empty()) {
			identifier = Identifier(std::move(original));
		}
		if (built_in_names) {
			// quoting a name skips this translation
			auto built_in_name = Translate(*built_in_names, identifier.GetIdentifierName());
			if (built_in_name) {
				identifier = Identifier(*built_in_name);
			}
		}
		return result;
	}

	SuggestionType AddSuggestionInternal(MatchState &state) const override {
		return inner->AddSuggestionInternal(state);
	}

	string ToString() const override {
		return inner->ToString();
	}

	void InitializeFirstSet(MatcherFirstSet &first_set, const GrammarLiteralTable &table) const override {
		Inner().InitializeFirstSet(first_set, table);
	}

private:
	const AtomicMatcher &Inner() const {
		return static_cast<const AtomicMatcher &>(*inner);
	}

private:
	unique_ptr<Matcher> inner;
	optional_ptr<const unordered_map<string, string>> built_in_names;
};

class ArabicMatcherFactory : public MatcherFactory {
public:
	explicit ArabicMatcherFactory(CreateMatcherFactoryInput &input)
	    : MatcherFactory(input.allocator, input.parsed_grammar, input.rules, input.keyword_helper,
	                     std::move(input.terminal_rules)),
	      helper(input.keyword_helper) {
	}

protected:
	unique_ptr<KeywordMatcher> CreateKeyword(const string &keyword, const KeywordInfo &info) const override {
		return make_uniq<ArabicKeywordMatcher>(keyword, info, helper);
	}

private:
	const PEGKeywordHelper &helper;
};

//===--------------------------------------------------------------------===//
// Dialect
//===--------------------------------------------------------------------===//
void ArabicDialect::ApplyGrammarChanges(GrammarChangesInput &input) {
	// حوّل(س إلى نص) reads better than حوّل(س باسم نص)
	auto rule = input.parsed_grammar.GetRule("CastArguments");
	if (!rule) {
		throw InternalException("The Arabic dialect requires a CastArguments rule");
	}
	auto transform_process = rule->transform_process;
	input.parsed_grammar.ReplaceRule("CastArguments <- Expression ('AS' / 'TO') Type", std::move(transform_process));
}

unique_ptr<Tokenizer> ArabicDialect::CreateTokenizer(CreateTokenizerInput &input) {
	return make_uniq<ArabicTokenizer>(input.keyword_helper);
}

unique_ptr<MatcherFactory> ArabicDialect::CreateMatcherFactory(CreateMatcherFactoryInput &input) {
	for (auto &entry : input.terminal_rules) {
		auto &rule_name = entry.first;
		if (entry.second->Type() != MatcherType::VARIABLE || rule_name == "SettingName") {
			// settings only have English names; this also makes SHOW work: اعرض جداول is SHOW TABLES
			continue;
		}
		optional_ptr<const unordered_map<string, string>> built_in_names;
		if (rule_name == "FunctionName" || rule_name == "TableFunctionName") {
			built_in_names = &ArabicWords::Functions();
		} else if (rule_name == "TypeName") {
			built_in_names = &ArabicWords::Types();
		}
		entry.second = make_uniq<ArabicNameMatcher>(std::move(entry.second), built_in_names);
	}
	return make_uniq<ArabicMatcherFactory>(input);
}

} // namespace duckdb
