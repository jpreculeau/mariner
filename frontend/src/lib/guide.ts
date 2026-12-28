import type { Lang } from "@/lib/i18n";

/** A section of the guide, as docs/_guide/guide.py lists it. */
export interface GuideSection {
  ids: string[];
  title: string;
  words: string;
}

export interface GuidePage {
  page: string;
  /** The first is the page itself. */
  sections: GuideSection[];
}

/** The guide is not there: Meepearl is run from its sources, say. */
export class NoGuide extends Error {}

async function fetched(lang: Lang, file: string): Promise<Response> {
  const answer = await fetch(`/guide/${lang}/${file}`);
  // For a file that is not there, Meepearl answers with its own page.
  if (!answer.ok) throw new NoGuide();
  return answer;
}

export async function guideContents(lang: Lang): Promise<GuidePage[]> {
  const answer = await fetched(lang, "contents.json");
  try {
    return await answer.json();
  } catch {
    throw new NoGuide();
  }
}

/** The text of a page, its links made to be followed from within the help. */
export async function guidePage(lang: Lang, page: string): Promise<string> {
  const text = await (await fetched(lang, `${page}.html`)).text();
  const main = new DOMParser()
    .parseFromString(text, "text/html")
    .querySelector("main[data-guide]");
  if (!main) throw new NoGuide();
  for (const link of main.querySelectorAll("a[href]")) {
    const href = link.getAttribute("href")!;
    const within = /^(?:([a-z-]+)\.html)?(?:#(.+))?$/.exec(href);
    if (within) {
      const [, other, id] = within;
      link.setAttribute(
        "href",
        `?help=${other ?? page}${id ? `.${encodeURIComponent(id)}` : ""}`,
      );
    } else {
      link.setAttribute("target", "_blank");
      link.setAttribute("rel", "noopener noreferrer");
    }
  }
  for (const picture of main.querySelectorAll("img")) {
    const source = picture.getAttribute("src") ?? "";
    picture.setAttribute("src", source.replace(/^\.\.\//, "/guide/"));
    picture.setAttribute("loading", "lazy");
  }
  return main.innerHTML;
}

/** As it is compared: neither accents nor capitals, letter for letter, and any
    apostrophe as the one of a keyboard. */
const plain = (text: string) =>
  Array.from(text.replace(/[‘’]/g, "'"), (letter) =>
    letter.normalize("NFD")[0].toLowerCase(),
  ).join("");

export interface Found {
  at: string;
  title: string;
  extract: string;
}

const AROUND = 60;

/** Finds *word* in a text, a hyphen within it or not: "wifi" and "Wi-Fi". */
const finder = (word: string) =>
  new RegExp(
    Array.from(word.replace(/([a-z0-9])-(?=[a-z0-9])/g, "$1"), (letter) =>
      letter.replace(/[\\^$.*+?()[\]{}|/]/, "\\$&"),
    ).join("-?"),
    "u",
  );

/** What is looked for, without what is around the words of a sentence. */
const wordsOf = (wanted: string) =>
  plain(wanted)
    .split(/\s+/)
    .map((word) => word.replace(/^[?!,;:«»“”"()]+|[?!,;:«»“”"().…]+$/g, ""))
    .filter(Boolean);

/** The sections that have every word that is looked for, titles first. */
export function searchGuide(
  pages: GuidePage[],
  wanted: string,
  most = 30,
): Found[] {
  const words = wordsOf(wanted).map(finder);
  if (words.length === 0) return [];
  const inTitle: Found[] = [];
  const inText: Found[] = [];
  for (const { page, sections } of pages) {
    for (const { ids, title, words: text } of sections) {
      const read = plain(`${title} ${text}`);
      if (!words.every((word) => word.test(read))) continue;
      const titled = words.every((word) => word.test(plain(title)));
      // Where the first of the words is in the text alone.
      const first = titled ? 0 : plain(text).search(words[0]);
      const from = Math.max(0, first - AROUND);
      const extract = Array.from(text)
        .slice(from, from + 2.5 * AROUND)
        .join("")
        .trim();
      (titled ? inTitle : inText).push({
        at: `${page}.${ids[0]}`,
        title,
        extract: extract && `${from ? "… " : ""}${extract} …`,
      });
    }
  }
  return [...inTitle, ...inText].slice(0, most);
}
