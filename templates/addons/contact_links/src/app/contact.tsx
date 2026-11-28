import { Linking, Pressable, ScrollView, Text } from 'react-native';
import { CONTACT_DETAILS, FEATURE_CHOICES } from '../addons/config';
import { buildContactLinks } from '../addons/contact';

export default function ContactScreen() {
  const mode = FEATURE_CHOICES.contact === 'web_only' ? 'web_only' : 'all';
  const links = buildContactLinks(CONTACT_DETAILS, mode);
  return (
    <ScrollView contentContainerStyle={{ padding: 24, gap: 16 }}>
      {links.map((link) => (
        <Pressable key={link.label} accessibilityRole="link" onPress={() => Linking.openURL(link.url)}>
          <Text style={{ fontSize: 18, textDecorationLine: 'underline' }}>{link.label}</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}
