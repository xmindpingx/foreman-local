// True when the about page should list the contact links under the description.
export function aboutShowsLinks(choice: string | undefined): boolean {
  return choice === 'name_description_links';
}
