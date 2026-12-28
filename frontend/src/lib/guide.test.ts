import { afterEach, describe, expect, it, vi } from "vitest";
import { guideContents, guidePage, NoGuide, searchGuide } from "./guide";

const answers = (text: string, status = 200) =>
  vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(() => Promise.resolve(new Response(text, { status })));

afterEach(() => vi.restoreAllMocks());

describe("a page of the guide", () => {
  it("has its links followed from within the help", async () => {
    const asked = answers(
      '<title>x</title><main data-guide="files"><a href="errors.html#error-network">1</a><a href="#top">2</a><a href="https.html">3</a><a href="https://example.org/a.html">4</a><img src="../images/a.png"></main>',
    );
    const holder = document.createElement("div");
    holder.innerHTML = await guidePage("fr", "files");
    expect(asked).toHaveBeenCalledWith("/guide/fr/files.html");
    const links = [...holder.querySelectorAll("a")];
    expect(links.map((link) => link.getAttribute("href"))).toEqual([
      "?help=errors.error-network",
      "?help=files.top",
      "?help=https",
      "https://example.org/a.html",
    ]);
    expect(links.map((link) => link.rel)).toEqual([
      "",
      "",
      "",
      "noopener noreferrer",
    ]);
    expect(holder.querySelector("img")).toHaveAttribute(
      "src",
      "/guide/images/a.png",
    );
  });

  it("is told from Meepearl's own page, given for what is not there", async () => {
    answers('<!DOCTYPE html><div id="root"></div>');
    await expect(guidePage("en", "files")).rejects.toThrow(NoGuide);
    await expect(guideContents("en")).rejects.toThrow(NoGuide);
    answers("", 404);
    await expect(guideContents("en")).rejects.toThrow(NoGuide);
  });
});

describe("searching the guide", () => {
  const pages = [
    {
      page: "screens",
      sections: [
        { ids: ["a"], title: "Les fichiers", words: "La résine, dit-on." },
        { ids: ["b", "c"], title: "Résine", words: "Dans la cuve." },
      ],
    },
  ];

  it("wants every word, whatever the accents, titles first", () => {
    expect(searchGuide(pages, " RESINE ").map(({ at }) => at)).toEqual([
      "screens.b",
      "screens.a",
    ]);
    expect(searchGuide(pages, "cuve resine").map(({ at }) => at)).toEqual([
      "screens.b",
    ]);
    expect(searchGuide(pages, "resine fichier dragon")).toEqual([]);
  });

  it.each([
    ["the one of a keyboard", "clé d'accès"],
    ["the one of the guide", "clé d’accès"],
  ])("takes any apostrophe: %s", (_, wanted) => {
    const told = "Ajoutez une clé d’accès, ou l'inverse.";
    const guide = [
      {
        page: "keys",
        sections: [{ ids: ["add"], title: "Ajouter", words: told }],
      },
    ];
    // Shown as it is written in the guide.
    expect(searchGuide(guide, wanted)[0].extract).toContain("clé d’accès");
    expect(searchGuide(guide, "l’inverse")).toHaveLength(1);
  });

  it.each([
    ["Un mot de passe perdu", "Mot de passe perdu ?"],
    ["A lost password", "lost password?"],
    ["Still good", "“Still good”"],
    ["Ne répond pas", "« Ne répond pas »."],
    ["Wi-Fi lent", "wifi lent"],
    ["The wifi of the printer", "Wi-Fi"],
    ["Files in .ctb", ".ctb"],
    ["The option --help", "--help"],
    ["The [sdcp] section", "[sdcp"],
    ["Written in C++", "c++"],
  ])("finds “%s” by %s", (title, wanted) => {
    const sections = [{ ids: ["a"], title, words: "" }];
    expect(searchGuide([{ page: "p", sections }], wanted)).toHaveLength(1);
  });

  it("shows where a word is, a hyphen or not", () => {
    const words = `${"a ".repeat(200)}the Wi-Fi is slow`;
    const guide = [
      { page: "p", sections: [{ ids: ["a"], title: "Slow", words }] },
    ];
    expect(searchGuide(guide, "wifi")[0].extract).toContain("the Wi-Fi is");
  });

  it("finds nothing for nothing", () => {
    expect(searchGuide(pages, "  ")).toEqual([]);
    expect(searchGuide(pages, " ? ")).toEqual([]);
  });
});
