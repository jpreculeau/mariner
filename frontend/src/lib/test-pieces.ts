import type { PrinterProfile } from "@/lib/api";
import type { TextKey } from "@/lib/i18n";
import sliced from "@/lib/sliced-rook.json";

/** The one that Meepearl carries: its file, and the two it comes from. */
export const ROOK = {
  file: "/test-pieces/meepearl-rook.stl",
  first: "https://www.thingiverse.com/thing:399545",
  makes: "https://www.thingiverse.com/thing:533652",
  licence: "https://creativecommons.org/licenses/by-sa/4.0/",
};

/** The rook ready to print, with times published for a standard resin. */
export interface SlicedRook {
  printer: string;
  file: string;
  /** In seconds: of a layer, and of the first ones. */
  exposure: number;
  bottom: number;
}

const slicedFor = new Map<string, SlicedRook>(
  Object.entries(sliced).map(([profile, told]) => [
    told.printer,
    {
      printer: told.printer,
      file: `/test-pieces/meepearl-rook-${profile}.${told.ending}`,
      exposure: told.exposure,
      bottom: told.bottom_exposure,
    },
  ]),
);

export const slicedRooks = [...slicedFor.values()];

/** The one for this printer: none where no times were found for it. */
export function slicedRookFor(
  printer: PrinterProfile | null | undefined,
): SlicedRook | undefined {
  return printer
    ? slicedFor.get(`${printer.brand} ${printer.model}`)
    : undefined;
}

export interface TestPiece {
  name: string;
  maker: string;
  /** What it checks, and when to take it. */
  checks: TextKey;
  /** Of who makes it: Meepearl holds no copy, which is not its to give. */
  site: string;
}

/** To set the exposure with, from the quickest to the most thorough. */
export const testPieces: TestPiece[] = [
  {
    name: "Validation Matrix v2",
    maker: "Photonsters",
    checks: "testPieces.checks.matrix",
    site: "https://www.printables.com/model/229429-photonsters-validation-matrix-v2",
  },
  {
    name: "XP Finder",
    maker: "Phrozen",
    checks: "testPieces.checks.xpFinder",
    site: "https://phrozen3d.com/pages/phrozens-xp-finder-and-rp-tester-test-model-download-and-tutorials",
  },
  {
    name: "Cones of Calibration V3",
    maker: "TableFlip Foundry",
    checks: "testPieces.checks.cones",
    site: "https://www.tableflipfoundry.com/3d-printing/the-cones-of-calibration-v3/",
  },
  {
    name: "Boxes of Calibration V4",
    maker: "J3D-Tech",
    checks: "testPieces.checks.boxes",
    site: "https://cults3d.com/en/3d-model/tool/j3d-tech-s-dimensional-calibration_v0-17",
  },
  {
    name: "Siraya Tech Test Model V5",
    maker: "Siraya Tech",
    checks: "testPieces.checks.siraya",
    site: "https://siraya.tech/pages/siraya-tech-test-model",
  },
  {
    name: "Town",
    maker: "AmeraLabs",
    checks: "testPieces.checks.town",
    site: "https://ameralabs.com/blog/town-calibration-part/",
  },
  {
    name: "Starship",
    maker: "3DRS",
    checks: "testPieces.checks.starship",
    site: "https://3drs.com/pages/3drs-starship-resin-calibration-test",
  },
];

/** How to go about it, by who made the boxes above. */
export const METHOD = "https://sites.google.com/j3dtech.com/calibrate/home";
