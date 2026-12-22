#pragma once

#include "duckdb/parser/peg/dialect_extension.hpp"

namespace duckdb {

//! DuckDB's own SQL dialect, with Arabic words accepted next to the English ones.
//!
//! The tokenizer replaces every Arabic keyword by its English counterpart, so DuckDB's grammar can be used as is. A
//! word that turns out to be used as a name (a column called اسم, say) gets its original spelling back in the matchers.
class ArabicDialect : public DialectExtension {
public:
	static constexpr const char *NAME = "arabic";

public:
	ArabicDialect() : DialectExtension(NAME) {
	}

	void ApplyGrammarChanges(GrammarChangesInput &input) override;
	unique_ptr<Tokenizer> CreateTokenizer(CreateTokenizerInput &input) override;
	unique_ptr<MatcherFactory> CreateMatcherFactory(CreateMatcherFactoryInput &input) override;
};

} // namespace duckdb
