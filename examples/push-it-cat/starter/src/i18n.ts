export type Language = 'en' | 'ko';
const preference = 'opengame-lang';

export function resolveLanguage(search: string, readSaved: () => string | null, locale: string): Language {
  const param = new URLSearchParams(search).get('lang');
  if (param === 'en' || param === 'ko') return param;
  try {
    const saved = readSaved();
    if (saved === 'en' || saved === 'ko') return saved;
  } catch {
    // Embedded browsers may deny even access to the storage object.
  }
  return /^ko\b/i.test(locale) ? 'ko' : 'en';
}

export let language = resolveLanguage(
  globalThis.location?.search ?? '',
  () => window.localStorage.getItem(preference),
  globalThis.navigator?.language ?? 'en',
);

export function tr(en: string, ko: string): string {
  return language === 'ko' ? ko : en;
}

/** Only leaf nodes carry data-ko. Composite controls keep their meters and icons. */
export function bindLanguage(refresh: () => void): void {
  const button = document.getElementById('btn-language')!;
  const labels = Array.from(document.querySelectorAll<HTMLElement>('[data-ko]'), el => ({
    el, en: el.textContent!, ko: el.dataset.ko!,
  }));
  const names = Array.from(document.querySelectorAll<HTMLElement>('[data-aria-ko]'), el => ({
    el, en: el.getAttribute('aria-label')!, ko: el.dataset.ariaKo!,
  }));
  function render(): void {
    document.documentElement.lang = language;
    for (const { el, en, ko } of labels) el.textContent = tr(en, ko);
    for (const { el, en, ko } of names) el.setAttribute('aria-label', tr(en, ko));
    document.title = document.querySelector('.hero-title')!.textContent!;
    button.textContent = tr('KO', 'EN');
    button.setAttribute('aria-label', tr('Switch to Korean', '영어로 전환'));
    refresh();
  }
  button.addEventListener('click', () => {
    language = language === 'en' ? 'ko' : 'en';
    try {
      window.localStorage.setItem(preference, language);
    } catch {
      // The active game still switches when the preference cannot be saved.
    }
    const url = new URL(location.href);
    if (url.searchParams.has('lang')) {
      url.searchParams.set('lang', language);
      history.replaceState(history.state, '', url);
    }
    button.blur();
    render();
  });
  render();
}
