export type ContactDetails = { phone: string; address: string; website: string };
export type ContactLink = { label: string; url: string };

// Builds links only from the details the user gave. Blank details produce no link.
// mode 'web_only' keeps just the website.
export function buildContactLinks(details: ContactDetails, mode: 'all' | 'web_only'): ContactLink[] {
  const links: ContactLink[] = [];
  if (mode === 'all') {
    const phone = details.phone.replace(/[^0-9+]/g, '');
    if (phone) links.push({ label: 'Call', url: `tel:${phone}` });
    const address = details.address.trim();
    if (address) links.push({ label: 'Map', url: `https://maps.google.com/?q=${encodeURIComponent(address)}` });
  }
  const website = details.website.trim();
  if (website) {
    links.push({ label: 'Website', url: /^https?:\/\//.test(website) ? website : `https://${website}` });
  }
  return links;
}
