#include "battadb_extension.hpp"

#include "arabic_dialect.hpp"
#include "duckdb/main/config.hpp"
#include "duckdb/main/extension/extension_loader.hpp"

namespace duckdb {

static void LoadInternal(ExtensionLoader &loader) {
	auto &config = DBConfig::GetConfig(loader.GetDatabaseInstance());
	DialectExtension::Register(config, make_shared_ptr<ArabicDialect>());
}

void BattadbExtension::Load(ExtensionLoader &loader) {
	LoadInternal(loader);
}

std::string BattadbExtension::Name() {
	return "battadb";
}

std::string BattadbExtension::Version() const {
#ifdef EXT_VERSION_BATTADB
	return EXT_VERSION_BATTADB;
#else
	return "";
#endif
}

} // namespace duckdb

extern "C" {

DUCKDB_CPP_EXTENSION_ENTRY(battadb, loader) {
	duckdb::LoadInternal(loader);
}
}
