# Provider features: verified rows (Sonnet research, 2026-11-28)

Target: Expo SDK 55, React Native 0.83, Expo Router. Every row is from a page a subagent fetched. "Not verified" means the page did not show it.

## Important: version mismatch
- Expo default template: the sdk-55 branch matches the target (expo ~55.0.32, RN 0.83.10, expo-router ~55.0.18). Its main branch is already on SDK 58.
- expo-local-first-template: Expo ~54, RN 0.81.4. Not SDK 55.
- create-expo-stack: README says SDK 54, releases say SDK 56. Not SDK 55.
- create-t3-turbo mobile app: Expo ~54.0.20, RN ~0.81.5. Not SDK 55.
- Ignite: React Navigation v7 based; no Expo Router in its docs; RN 0.81 in its stack table.
- expo/agent-templates: Expo ^56 and RN 0.85. Not SDK 55.
- rnr-starter (uginy) and Obytes: SDK 54 / RN 0.81.5 in package.json (Obytes uses expo-router ~6.0.22).
So no provider's own starter matches SDK 55 except the Expo default template on its sdk-55 branch. Upgrades are needed for the rest.

## 1. Expo default template (sdk-55 branch)
| Item | Packages | Backend | Notes |
|---|---|---|---|
| File-based routing | expo-router, expo-linking, expo-constants | no | Excludes plain React Navigation |
| Bottom tab navigation | expo-router, @react-navigation/bottom-tabs | no | Screen files not seen |
| Splash screen control | expo-splash-screen | no | |
| Custom fonts | expo-font | no | |
| Optimized images | expo-image | no | |
| SF Symbols icons | expo-symbols | no | iOS-first; needs fallback |
| Glass effect UI | expo-glass-effect | no | iOS only |
| In-app browser | expo-web-browser | no | |
| Animations and gestures | react-native-reanimated, react-native-worklets, react-native-gesture-handler | no | versions must match |
| Web target | react-native-web, react-dom | no | native-only modules need web fallback |
| System UI and status bar | expo-system-ui, expo-status-bar | no | |

## 2. expo-local-first-template (expo-starter, not SDK 55)
| Item | Packages | Backend | Notes |
|---|---|---|---|
| Local SQLite storage | expo-sqlite (sql.js on web) | no | pinned to SDK 54 |
| Drizzle ORM with live queries | drizzle-orm, drizzle-zod, drizzle-kit | no | migrations via bun |
| Expo Router navigation | expo-router ~6.0.10 | no | |
| NativeWind styling | nativewind ^4.1.23, tailwindcss 3.4.1 | no | conflicts with StyleSheet-only |
| rn-reusables UI kit | @radix-ui/*, lucide-react-native | no | Radix is web-oriented |
| Dark/light theming | next-themes, expo-system-ui | no | next-themes is web-oriented |
| Forms and validation | react-hook-form, @hookform/resolvers, zod 3 | no | zod 3 vs zod 4 clash risk |
| Global state | zustand ^4.5.6 | no | |
| Fast key-value storage | react-native-mmkv ^3.3.3 | no | needs dev client |
| Notifications | expo-notifications | no | screen use not verified |
| Lists and bottom sheet | @shopify/flash-list, @gorhom/bottom-sheet | no | needs Reanimated, Gesture Handler |
| Animation stack | react-native-reanimated, worklets, gesture-handler | no | tied to RN 0.81 |
| Web export | react-native-web, gh-pages | no | build:web script |
| Dev tooling (Biome, EAS, CI) | @biomejs/biome, expo-dev-client | no | conflicts with ESLint/Prettier |

## 3. create-expo-stack (CES) and create-t3-turbo (T3T)
| Item | Provider | Packages | Backend | Notes |
|---|---|---|---|---|
| Expo Router option | CES | expo-router | no | |
| Tabs option | CES | not verified | no | needs nav flag |
| Drawer option | CES | not verified | no | not with tabs unless checked |
| NativeWind option | CES | nativewind v4 | no | conflicts with Unistyles/StyleSheet |
| Unistyles option | CES | unistyles v3 | no | pick one styling lib |
| StyleSheet option | CES | none | no | lowest risk |
| Supabase option | CES | supabase v2 | yes | exclusive with Firebase |
| Firebase option | CES | firebase v10 | yes | exclusive with Supabase |
| i18next option | CES | not verified | no | |
| Vexo analytics option | CES | not verified | yes (API key) | needs an account |
| Import alias option | CES | none | no | |
| Ignite option | CES | not verified | no | replaces CES templates |
| NativewindUI templates | CES | nativewind UI v1 | no | needs NativeWind |
| Expo app on Router with NativeWind v5 | T3T | nativewind 5 preview, react-native-css | no | SDK 54; v5 is preview |
| tRPC v11 typed API | T3T | @trpc/client, @trpc/server, superjson | yes | web server must be deployed |
| Better Auth with Expo plugin | T3T | better-auth, @better-auth/expo, expo-secure-store | yes | needs db package |
| OAuth auth-proxy plugin | T3T | better-auth proxy plugin | yes | dev and preview only |
| Posts API sample | T3T | tRPC, Drizzle | yes for writes | template example |
| Drizzle with Supabase DB | T3T | drizzle, supabase | yes | edge-bound config |
| TanStack Query and Legend List | T3T | @tanstack/react-query, @legendapp/list | query needs backend | |

## 4. Ignite and expo/agent-templates
| Item | Provider | Packages | Backend | Notes |
|---|---|---|---|---|
| Theming with dark colors | Ignite | expo-font | no | tied to Ignite theme folder |
| i18n with RTL | Ignite | expo-localization | no | |
| MMKV state persistence | Ignite | react-native-mmkv | no | needs dev build |
| Component library | Ignite | not verified | no | |
| Navigation persistence | Ignite | React Navigation v7 | no | conflicts with Expo Router |
| REST client (apisauce) | Ignite | none | yes | |
| Reactotron and Maestro/Jest | Ignite | none | no | |
| Edge-to-edge Android UI | Ignite | react-native-edge-to-edge | no | |
| agent-default starter | expo/agent-templates | expo-router, expo-image, expo-haptics, expo-symbols, expo-web-browser | no | SDK 56 |

## 5. Obytes and rnr-starter (uginy/rnr-starter)
| Item | Provider | Packages | Backend | Notes |
|---|---|---|---|---|
| Expo Router examples | Obytes | expo-router ~6.0.22 | no | |
| Auth flow with Zustand and MMKV | Obytes | expo-router, expo-crypto | yes | MMKV needs dev client |
| Forms with validation | Obytes | none specific | no | README and site disagree on library |
| Data fetching (React Query, Axios) | Obytes | none | yes | |
| Localization (i18next) | Obytes | expo-localization | no | |
| Minimal UI kit with uniwind | Obytes | expo-image, expo-font | no | conflicts with NativeWind |
| Multi-environment builds | Obytes | expo-constants, expo-dev-client | no | tied to EAS |
| Storage guide with MMKV | Obytes | react-native-mmkv 4.x | no | |
| CI/CD workflows | Obytes | none | no | needs GitHub and EAS |
| Testing (Jest, RNTL, Maestro) | Obytes | jest-expo | no | |
| Sentry recipe | Obytes | not verified | yes | Sentry account |
| Dark/light theme | rnr-starter | expo-system-ui, expo-navigation-bar | no | NativeWind 4 |
| 50+ UI components | rnr-starter | none | no | NativeWind 4 + Tailwind 3.3.5 |
| Bottom sheets | rnr-starter | @gorhom/bottom-sheet | no | |
| Data tables | rnr-starter | FlashList 2.0 | no | |
| Toast notifications | rnr-starter | sonner | no | |
| i18n with RTL | rnr-starter | expo-localization | no | overlaps Obytes i18n |
| Image picker and haptics | rnr-starter | expo-image-picker, expo-haptics | no | dependency only |
| Secure storage | rnr-starter | expo-secure-store | no | dependency only |

## Not verified (from the subagents)
- expo-sqlite-starter-template: no repo of that exact name was found.
- craft-rn: no npm or GitHub package of that name was found (a possible match, rn-craft, is an ESLint plugin and is not an app template).
- rnr-starter: ambiguous; uginy/rnr-starter is used here, founded-labs/react-native-reusables is the other candidate.
- Screens (settings, about, contact, gallery, onboarding) were not named by most providers.
- Last-commit dates are repo-level only, and some are from search results.
