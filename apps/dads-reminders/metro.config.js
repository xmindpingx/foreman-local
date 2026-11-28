const { getDefaultConfig } = require('expo/metro-config');

// expo-sqlite on web loads wa-sqlite.wasm as an asset, so Metro must treat .wasm files as assets.
const config = getDefaultConfig(__dirname);
config.resolver.assetExts.push('wasm');

module.exports = config;
