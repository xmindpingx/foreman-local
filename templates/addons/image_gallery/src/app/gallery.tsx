import { ScrollView, Text, View } from 'react-native';
import { placeholderTiles } from '../addons/gallery';

export default function GalleryScreen() {
  return (
    <ScrollView contentContainerStyle={{ padding: 16, flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {placeholderTiles(9).map((tile) => (
        <View key={tile.id} style={{ width: '31%', aspectRatio: 1, borderRadius: 8, backgroundColor: '#8884', alignItems: 'center', justifyContent: 'center' }}>
          <Text>{tile.label}</Text>
        </View>
      ))}
    </ScrollView>
  );
}
