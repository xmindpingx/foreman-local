const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);
// expo-sqlite on web loads wa-sqlite.wasm as an asset; Metro needs 'wasm' in assetExts.
config.resolver.assetExts.push('wasm');

module.exports = config;
