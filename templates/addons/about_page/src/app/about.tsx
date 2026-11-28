import { Linking, Pressable, ScrollView, Text } from 'react-native';
import { APP_DESCRIPTION, APP_NAME, CONTACT_DETAILS, FEATURE_CHOICES } from '../addons/config';
import { aboutShowsLinks } from '../addons/about';
import { buildContactLinks } from '../addons/contact';

export default function AboutScreen() {
  const mode = FEATURE_CHOICES.contact === 'web_only' ? 'web_only' : 'all';
  const links = aboutShowsLinks(FEATURE_CHOICES.about) ? buildContactLinks(CONTACT_DETAILS, mode) : [];
  return (
    <ScrollView contentContainerStyle={{ padding: 24, gap: 16 }}>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700' }}>{APP_NAME}</Text>
      <Text style={{ fontSize: 16 }}>{APP_DESCRIPTION}</Text>
      {links.map((link) => (
        <Pressable key={link.label} accessibilityRole="link" onPress={() => Linking.openURL(link.url)}>
          <Text style={{ fontSize: 16, textDecorationLine: 'underline' }}>{link.label}</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}
