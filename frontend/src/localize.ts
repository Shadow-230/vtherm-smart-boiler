// The page's texts, in Home Assistant's language (CLAUDE.md: the plugin has no language of its
// own). English is the source; the files live beside the built page, where the plugin also reads
// the sidebar title from them.
import en from "../../custom_components/vtherm_smart_boiler/frontend/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/frontend/translations/pl.json";

export interface Texts {
  [key: string]: string | Texts;
}

export const LANGUAGES: Readonly<Record<string, Texts>> = { en, pl };

/** The texts for a language code: "pl-PL" falls back to "pl", an unknown one to English. */
export function textsFor(language: string | undefined): Texts {
  if (!language) return LANGUAGES.en;
  const code = language.toLowerCase();
  return LANGUAGES[code] ?? LANGUAGES[code.split("-")[0]] ?? LANGUAGES.en;
}

function lookup(texts: Texts, key: string): string | undefined {
  let node: string | Texts | undefined = texts;
  for (const part of key.split(".")) {
    if (typeof node !== "object") return undefined;
    node = node[part];
  }
  return typeof node === "string" ? node : undefined;
}

/** The text of `key` ("panel.title") in `language`, else in English, else the key itself;
 * each `{name}` in it replaced by `values[name]`. */
export function localize(
  language: string | undefined,
  key: string,
  values?: Record<string, string>,
): string {
  const text = lookup(textsFor(language), key) ?? lookup(LANGUAGES.en, key) ?? key;
  return values ? text.replace(/\{(\w+)\}/g, (all, name: string) => values[name] ?? all) : text;
}

export type PluralForm = "one" | "few" | "many" | "other";

/** The plural form `value` takes in `language`, written with `digits` decimals ("1.0" is no
 * "one"): the ending of a text's key where a noun changes with the number. "other" for any other
 * form and for a language this browser does not know. */
export function pluralOf(value: number, language: string, digits: number): PluralForm {
  try {
    if (!Intl.PluralRules.supportedLocalesOf(language).length) return "other";
    const shown = { minimumFractionDigits: digits, maximumFractionDigits: digits };
    const form = new Intl.PluralRules(language, shown).select(value);
    return form === "one" || form === "few" || form === "many" ? form : "other";
  } catch {
    return "other"; // no language tag at all
  }
}

/** Every key of a text tree, dotted ("panel.title"). */
export function keysOf(texts: Texts, prefix = ""): string[] {
  return Object.entries(texts).flatMap(([name, value]) =>
    typeof value === "string" ? [`${prefix}${name}`] : keysOf(value, `${prefix}${name}.`),
  );
}
