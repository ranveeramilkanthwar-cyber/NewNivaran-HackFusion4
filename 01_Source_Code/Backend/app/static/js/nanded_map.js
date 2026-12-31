(() => {
  "use strict";

  // Watermark-free 16-taluka Nanded District GIS polygons traced directly from the
  // district tehsil & road maps (viewBox 0 0 640 760), with canonical names.
  const TALUKA_DATA = [
    {
      name: "Mahur", mr: "माहूर", cx: 458.4, cy: 69.6, lat: "19.83°N", lon: "77.91°E",
      tag: "North Plateau & Renuka Devi Zone", color: "#14B8A6", explodeDx: 26.0, explodeDy: -48.1,
      path: "M 477,20 L 491,35 L 509,35 L 516,41 L 523,41 L 525,45 L 514,58 L 513,73 L 500,70 L 495,75 L 494,84 L 503,97 L 491,95 L 486,100 L 494,116 L 468,105 L 455,128 L 433,102 L 414,106 L 406,99 L 403,101 L 401,96 L 405,88 L 397,76 L 406,66 L 408,56 L 417,44 L 423,44 L 440,29 L 448,30 L 457,26 L 462,29 L 476,21 Z"
    },
    {
      name: "Kinwat", mr: "किनवट", cx: 529.3, cy: 174.1, lat: "19.63°N", lon: "78.20°E",
      tag: "Penganga Forest Belt (SH-78)", color: "#3B82F6", explodeDx: 38.9, explodeDy: -34.0,
      path: "M 561,22 L 565,26 L 556,39 L 563,46 L 569,46 L 583,27 L 585,34 L 579,48 L 580,54 L 585,59 L 597,61 L 598,68 L 610,77 L 611,82 L 601,112 L 588,124 L 579,123 L 570,135 L 580,145 L 580,151 L 587,162 L 585,166 L 588,174 L 575,184 L 588,217 L 586,226 L 582,228 L 575,224 L 565,235 L 553,234 L 535,251 L 533,273 L 540,288 L 534,301 L 533,320 L 525,323 L 510,316 L 502,317 L 498,313 L 483,318 L 483,310 L 472,303 L 463,290 L 455,289 L 440,274 L 440,251 L 445,244 L 444,237 L 466,221 L 468,211 L 484,223 L 504,214 L 516,195 L 511,186 L 518,187 L 533,182 L 538,177 L 541,156 L 537,143 L 526,135 L 513,133 L 494,142 L 476,119 L 463,124 L 461,120 L 469,107 L 491,119 L 496,114 L 487,99 L 492,97 L 497,101 L 504,95 L 496,79 L 502,72 L 511,76 L 516,71 L 517,55 L 527,47 L 522,39 L 513,36 L 516,28 L 536,34 L 544,33 L 560,23 Z"
    },
    {
      name: "Hadgaon", mr: "हदगाव", cx: 283.8, cy: 228.1, lat: "19.49°N", lon: "77.67°E",
      tag: "North Agricultural Zone", color: "#22C55E", explodeDx: -1.1, explodeDy: -38.5,
      path: "M 240,131 L 263,134 L 279,145 L 293,145 L 308,164 L 310,180 L 307,184 L 312,189 L 330,192 L 339,198 L 354,199 L 347,213 L 330,227 L 330,232 L 335,237 L 353,239 L 342,249 L 345,259 L 335,271 L 334,290 L 330,296 L 295,304 L 281,304 L 252,288 L 228,294 L 212,279 L 212,272 L 235,257 L 230,247 L 235,238 L 240,237 L 252,223 L 252,214 L 243,203 L 245,195 L 238,175 L 247,164 L 242,158 L 242,137 L 239,132 Z"
    },
    {
      name: "Himayatnagar", mr: "हिमायतनगर", cx: 395.5, cy: 252.7, lat: "19.40°N", lon: "77.87°E",
      tag: "North-East Highway Corridor", color: "#10B981", explodeDx: 25.0, explodeDy: -30.7,
      path: "M 419,196 L 434,209 L 441,204 L 446,205 L 450,213 L 451,228 L 439,236 L 441,244 L 438,247 L 436,274 L 422,285 L 419,283 L 401,292 L 383,293 L 370,298 L 359,294 L 334,297 L 341,266 L 349,256 L 346,249 L 357,238 L 376,229 L 381,228 L 389,235 L 396,228 L 388,218 L 396,212 L 395,203 L 402,201 L 411,207 L 418,197 Z"
    },
    {
      name: "Ardhapur", mr: "अर्धापूर", cx: 200.8, cy: 305.1, lat: "19.27°N", lon: "77.38°E",
      tag: "Godavari North Bank", color: "#EC4899", explodeDx: -26.2, explodeDy: -23.9,
      path: "M 182,271 L 196,280 L 208,281 L 228,300 L 250,292 L 262,299 L 265,307 L 258,319 L 248,310 L 238,315 L 229,311 L 222,319 L 218,333 L 204,332 L 199,337 L 201,340 L 195,344 L 179,332 L 174,324 L 177,317 L 169,306 L 154,307 L 146,302 L 146,295 L 151,288 L 159,291 L 171,284 L 177,278 L 177,273 L 181,272 Z"
    },
    {
      name: "Nanded", mr: "नांदेड शहर", cx: 162.6, cy: 354.8, lat: "19.16°N", lon: "77.31°E",
      tag: "District HQ & Municipal City", color: "#0EA5E9", explodeDx: -35.3, explodeDy: -8.4, isCity: true,
      path: "M 139,307 L 167,309 L 174,318 L 172,325 L 175,331 L 195,347 L 200,343 L 210,354 L 211,364 L 202,376 L 201,384 L 212,391 L 205,398 L 201,399 L 190,392 L 180,397 L 173,394 L 165,384 L 155,389 L 148,382 L 138,384 L 134,380 L 128,386 L 116,376 L 126,368 L 130,360 L 121,351 L 122,327 L 138,308 Z"
    },
    {
      name: "Mudkhed", mr: "मुदखेड", cx: 238.9, cy: 362.7, lat: "19.17°N", lon: "77.52°E",
      tag: "Railway Junction Hub", color: "#F97316", explodeDx: -27.7, explodeDy: -12.4,
      path: "M 229,315 L 235,318 L 242,315 L 253,318 L 255,342 L 262,348 L 269,346 L 268,356 L 274,362 L 282,361 L 285,364 L 284,372 L 277,370 L 267,373 L 261,379 L 259,396 L 252,402 L 247,419 L 233,403 L 209,387 L 209,380 L 205,376 L 215,358 L 208,350 L 203,350 L 205,337 L 217,336 L 223,330 L 228,316 Z"
    },
    {
      name: "Bhokar", mr: "भोकर", cx: 336.6, cy: 340.0, lat: "19.22°N", lon: "77.67°E",
      tag: "Central-East Administrative Hub", color: "#A855F7", explodeDx: 23.0, explodeDy: -21.2,
      path: "M 397,295 L 405,306 L 415,306 L 417,309 L 405,310 L 399,316 L 402,322 L 393,338 L 396,353 L 388,368 L 394,379 L 392,385 L 380,376 L 355,392 L 345,383 L 339,389 L 323,384 L 320,387 L 315,382 L 312,385 L 306,384 L 283,358 L 273,355 L 276,348 L 270,342 L 264,344 L 258,338 L 258,321 L 269,304 L 284,309 L 304,310 L 312,305 L 333,301 L 359,299 L 373,302 L 377,298 L 396,296 Z"
    },
    {
      name: "Loha", mr: "लोहा", cx: 122.8, cy: 439.8, lat: "18.95°N", lon: "77.11°E",
      tag: "West Highway Corridor", color: "#8B5CF6", explodeDx: -37.9, explodeDy: 12.6,
      path: "M 118,381 L 127,390 L 144,387 L 157,395 L 165,390 L 178,400 L 189,396 L 203,407 L 213,396 L 227,408 L 230,407 L 235,413 L 231,417 L 231,427 L 226,428 L 220,436 L 218,451 L 221,458 L 214,463 L 215,460 L 210,455 L 192,454 L 178,430 L 179,426 L 174,421 L 169,422 L 162,430 L 165,437 L 157,452 L 149,447 L 134,454 L 126,448 L 117,454 L 114,452 L 108,458 L 110,464 L 104,475 L 94,481 L 87,480 L 82,485 L 98,512 L 96,514 L 84,507 L 78,513 L 88,520 L 84,526 L 80,523 L 71,524 L 66,520 L 52,524 L 53,513 L 48,502 L 55,493 L 55,481 L 45,473 L 32,477 L 25,467 L 32,457 L 40,463 L 46,455 L 50,458 L 60,449 L 71,429 L 66,416 L 76,409 L 75,397 L 78,393 L 83,398 L 95,394 L 107,395 L 117,382 Z"
    },
    {
      name: "Umri", mr: "उमरी", cx: 306.2, cy: 412.1, lat: "19.04°N", lon: "77.69°E",
      tag: "East Central Taluka", color: "#D946EF", explodeDx: 15.8, explodeDy: 23.9,
      path: "M 292,370 L 304,385 L 320,392 L 325,388 L 333,388 L 337,392 L 347,388 L 354,395 L 365,386 L 374,387 L 374,399 L 364,397 L 359,402 L 358,411 L 342,413 L 339,410 L 334,415 L 343,423 L 338,437 L 327,434 L 322,439 L 331,446 L 329,451 L 326,449 L 321,454 L 326,464 L 324,468 L 312,462 L 303,451 L 296,454 L 292,441 L 281,428 L 276,425 L 265,427 L 258,419 L 251,418 L 254,407 L 265,395 L 262,390 L 265,378 L 280,377 L 291,371 Z"
    },
    {
      name: "Dharmabad", mr: "धर्माबाद", cx: 371.7, cy: 465.4, lat: "18.90°N", lon: "77.85°E",
      tag: "Telangana Border Gateway", color: "#6366F1", explodeDx: 25.4, explodeDy: 24.5,
      path: "M 352,413 L 359,414 L 364,427 L 362,430 L 367,435 L 378,432 L 383,436 L 381,444 L 386,449 L 397,447 L 393,460 L 400,467 L 405,464 L 410,467 L 417,479 L 437,497 L 434,501 L 421,496 L 394,506 L 384,500 L 361,495 L 353,483 L 334,479 L 327,469 L 328,461 L 323,456 L 324,451 L 329,454 L 334,448 L 324,438 L 327,436 L 336,439 L 345,424 L 338,416 L 351,414 Z"
    },
    {
      name: "Kandhar", mr: "कंधार", cx: 146.6, cy: 501.7, lat: "18.88°N", lon: "77.20°E",
      tag: "South-West Historic Fort Zone", color: "#06B6D4", explodeDx: -31.4, explodeDy: 25.9,
      path: "M 172,425 L 182,436 L 187,452 L 193,458 L 207,459 L 211,465 L 206,472 L 208,482 L 205,486 L 211,493 L 211,529 L 189,529 L 168,542 L 152,542 L 142,556 L 132,551 L 127,555 L 106,549 L 100,555 L 70,560 L 68,554 L 71,550 L 72,529 L 88,528 L 93,523 L 91,518 L 100,511 L 98,502 L 85,488 L 85,484 L 100,483 L 109,474 L 113,455 L 117,458 L 127,453 L 133,459 L 149,451 L 155,460 L 162,452 L 168,436 L 167,429 L 171,426 Z"
    },
    {
      name: "Naigaon", mr: "नायगाव", cx: 255.3, cy: 479.0, lat: "18.88°N", lon: "77.51°E",
      tag: "Central-South Belt (Khairgaon)", color: "#F43F5E", explodeDx: -11.2, explodeDy: 32.1,
      path: "M 239,415 L 265,430 L 278,429 L 288,439 L 290,451 L 298,459 L 303,456 L 314,468 L 318,466 L 325,472 L 315,478 L 308,475 L 303,480 L 302,487 L 294,488 L 286,498 L 277,496 L 272,501 L 273,507 L 263,521 L 271,530 L 278,530 L 266,548 L 263,544 L 265,540 L 258,533 L 250,538 L 245,533 L 229,536 L 223,531 L 214,530 L 213,516 L 217,505 L 210,472 L 213,469 L 219,470 L 228,458 L 222,452 L 224,434 L 229,435 L 235,429 L 238,416 Z"
    },
    {
      name: "Biloli", mr: "बिलोली", cx: 325.9, cy: 528.7, lat: "18.77°N", lon: "77.72°E",
      tag: "Godavari Confluence Zone", color: "#2DD4BF", explodeDx: 9.6, explodeDy: 36.7,
      path: "M 328,477 L 337,484 L 353,486 L 363,499 L 383,502 L 390,510 L 370,557 L 360,549 L 345,568 L 331,576 L 325,572 L 318,576 L 312,573 L 301,581 L 288,573 L 275,559 L 272,548 L 283,528 L 278,523 L 270,525 L 268,522 L 279,502 L 286,502 L 294,493 L 300,493 L 309,481 L 317,483 L 327,478 Z"
    },
    {
      name: "Mukhed", mr: "मुखेड", cx: 203.2, cy: 596.1, lat: "18.70°N", lon: "77.36°E",
      tag: "South-West Upland Region", color: "#D97706", explodeDx: -16.5, explodeDy: 41.0,
      path: "M 192,533 L 218,534 L 229,541 L 245,538 L 251,545 L 258,537 L 261,540 L 259,546 L 268,552 L 274,565 L 268,573 L 272,588 L 256,592 L 251,597 L 248,604 L 255,613 L 234,633 L 230,657 L 234,669 L 230,680 L 220,686 L 204,681 L 200,676 L 202,666 L 197,661 L 188,666 L 171,649 L 159,652 L 150,644 L 169,623 L 159,612 L 160,597 L 148,588 L 137,587 L 125,574 L 117,576 L 114,569 L 134,557 L 141,562 L 151,553 L 153,546 L 168,547 L 191,534 Z"
    },
    {
      name: "Degloor", mr: "देगलूर", cx: 273.1, cy: 647.2, lat: "18.55°N", lon: "77.58°E",
      tag: "Southernmost Border (SH-104)", color: "#84CC16", explodeDx: -2.7, explodeDy: 46.9,
      path: "M 274,570 L 283,572 L 301,585 L 309,578 L 326,577 L 331,580 L 338,573 L 346,571 L 347,580 L 353,589 L 354,604 L 346,618 L 338,616 L 319,626 L 311,616 L 297,618 L 292,623 L 292,633 L 288,640 L 295,648 L 293,651 L 287,646 L 277,656 L 286,663 L 282,667 L 268,664 L 263,669 L 275,680 L 272,688 L 260,700 L 261,707 L 270,715 L 276,716 L 280,723 L 272,729 L 261,722 L 256,727 L 256,737 L 238,742 L 232,739 L 223,724 L 203,724 L 199,719 L 213,707 L 212,700 L 219,690 L 236,676 L 233,656 L 237,651 L 237,631 L 248,627 L 258,614 L 252,603 L 253,598 L 259,594 L 268,595 L 274,589 L 275,581 L 271,576 L 273,571 Z"
    }
  ];

  // Separate structured Wards / Localities list for ALL 16 talukas so Officers recognize exact locations
  const TALUKA_WARDS = {
    "Nanded": [
      { code: "Ward 01", name: "Vazirabad / Wazirabad", note: "Central Commercial & Civic Hub" },
      { code: "Ward 02", name: "CIDCO", note: "New Nanded Planned Sector" },
      { code: "Ward 03", name: "Taroda", note: "North Ring Road & Colleges" },
      { code: "Ward 04", name: "Itwara", note: "Old City & Heritage Core" },
      { code: "Ward 05", name: "Shivaji Nagar", note: "East Residential Ward" },
      { code: "Ward 06", name: "Anand Nagar", note: "North-Central Residential" },
      { code: "Ward 07", name: "Bhagya Nagar", note: "Civil Hospital & Bus Corridor" },
      { code: "Ward 08", name: "Workshop Corner", note: "Main Commercial Junction" },
      { code: "Ward 09", name: "Hingoli Gate", note: "North Entry Arterial" },
      { code: "Ward 10", name: "Gokul Nagar", note: "Central Housing Sector" },
      { code: "Ward 11", name: "New Mondha", note: "APMC Market & Trade Zone" },
      { code: "Ward 12", name: "Ganesh Nagar", note: "Mid-Town Residential" },
      { code: "Ward 13", name: "Hyder Bagh", note: "South-East Residential" },
      { code: "Ward 14", name: "Kautha", note: "South Riverbank Sector" },
      { code: "Ward 15", name: "Waghala", note: "South-West Municipal Belt" },
      { code: "Ward 16", name: "Asarjan", note: "Outer Ring & Industrial Zone" },
      { code: "Ward 17", name: "Vishnu Nagar", note: "West Residential Area" },
      { code: "Ward 18", name: "Degloor Naka", note: "South Highway Entry" },
      { code: "Ward 19", name: "Peer Burhan Nagar", note: "North-East Growth Zone" },
      { code: "Ward 20", name: "Airport / Malegaon Rd", note: "North-West Transit Belt" }
    ],
    "Mahur": [
      { code: "Ward 01", name: "Mahur Town", note: "Central Market & Civic Ward" },
      { code: "Ward 02", name: "Anjankhed", note: "South-West Village Circle" },
      { code: "Ward 03", name: "Wai", note: "East Rural Ward" },
      { code: "Ward 04", name: "Sindkhed", note: "SH-78 Junction Ward" }
    ],
    "Kinwat": [
      { code: "Ward 01", name: "Kinwat Town", note: "Taluka HQ & Municipal Core" },
      { code: "Ward 02", name: "Islapur", note: "South Corridor Ward" },
      { code: "Ward 03", name: "Dhanora", note: "West Rural Belt" },
      { code: "Ward 04", name: "Chikli", note: "East Border Ward" }
    ],
    "Hadgaon": [
      { code: "Ward 01", name: "Hadgaon Town", note: "Taluka HQ & Market" },
      { code: "Ward 02", name: "Tamsa", note: "South-Central Hub" },
      { code: "Ward 03", name: "Pimparkhed", note: "Rural Feeder Ward" }
    ],
    "Himayatnagar": [
      { code: "Ward 01", name: "Himayatnagar Town", note: "Central Highway Ward" },
      { code: "Ward 02", name: "Pathrad", note: "North-West Circle" },
      { code: "Ward 03", name: "Pota", note: "South Rural Sector" },
      { code: "Ward 04", name: "Nandagaon", note: "East Rural Ward" }
    ],
    "Ardhapur": [
      { code: "Ward 01", name: "Ardhapur Town", note: "Taluka HQ Ward" },
      { code: "Ward 02", name: "Lahan", note: "North-East Rural Circle" },
      { code: "Ward 03", name: "Malegaon", note: "West Highway Belt" }
    ],
    "Mudkhed": [
      { code: "Ward 01", name: "Mudkhed Town", note: "Railway Junction Ward" },
      { code: "Ward 02", name: "Barad", note: "North-West Rural Circle" },
      { code: "Ward 03", name: "Mughat", note: "South-West Belt" }
    ],
    "Bhokar": [
      { code: "Ward 01", name: "Bhokar Town", note: "Central HQ Ward" },
      { code: "Ward 02", name: "Kinhi", note: "North Rural Belt" },
      { code: "Ward 03", name: "Thara", note: "West Rural Ward" },
      { code: "Ward 04", name: "Jamdhari", note: "East Sector" }
    ],
    "Umri": [
      { code: "Ward 01", name: "Umri Town", note: "Taluka HQ Ward" },
      { code: "Ward 02", name: "Sindhi", note: "North Rural Circle" },
      { code: "Ward 03", name: "Takli", note: "South-East Sector" },
      { code: "Ward 04", name: "Pethumri", note: "Central Bazaar Ward" }
    ],
    "Dharmabad": [
      { code: "Ward 01", name: "Dharmabad Town", note: "Border Transit HQ" },
      { code: "Ward 02", name: "Babulgaon", note: "West Rural Circle" },
      { code: "Ward 03", name: "Karkheli", note: "North Feeder Ward" }
    ],
    "Loha": [
      { code: "Ward 01", name: "Loha Town", note: "Highway Corridor HQ" },
      { code: "Ward 02", name: "Sonkhed", note: "North-East Market Circle" },
      { code: "Ward 03", name: "Malgund", note: "West Rural Sector" },
      { code: "Ward 04", name: "Malegaon", note: "South-West Highway Ward" }
    ],
    "Kandhar": [
      { code: "Ward 01", name: "Kandhar Town", note: "Historic Fort HQ Ward" },
      { code: "Ward 02", name: "Bahadarpura", note: "East Civic Sector" },
      { code: "Ward 03", name: "Pangri", note: "South-West Rural Ward" }
    ],
    "Naigaon": [
      { code: "Ward 01", name: "Naigaon Town", note: "Khairgaon / HQ Ward" },
      { code: "Ward 02", name: "Narsi", note: "Central Junction Circle" },
      { code: "Ward 03", name: "Rui", note: "North-West Rural Belt" },
      { code: "Ward 04", name: "Kator", note: "North-East Sector" }
    ],
    "Biloli": [
      { code: "Ward 01", name: "Biloli Town", note: "Taluka HQ Ward" },
      { code: "Ward 02", name: "Gunj", note: "South Rural Circle" },
      { code: "Ward 03", name: "Kuntur", note: "West Border Ward" },
      { code: "Ward 04", name: "Lohagaon", note: "North-West Junction" }
    ],
    "Mukhed": [
      { code: "Ward 01", name: "Mukhed Town", note: "Taluka HQ & Market" },
      { code: "Ward 02", name: "Jamb", note: "East Rural Belt" },
      { code: "Ward 03", name: "Ravi", note: "West Rural Ward" },
      { code: "Ward 04", name: "Hipalnar", note: "South Highway Sector" }
    ],
    "Degloor": [
      { code: "Ward 01", name: "Degloor Town", note: "Southern HQ & SH-104" },
      { code: "Ward 02", name: "Hanegaon", note: "South-West Rural Belt" },
      { code: "Ward 03", name: "Shirur", note: "East Border Ward" },
      { code: "Ward 04", name: "Karadkhed", note: "South Transit Ward" }
    ]
  };

  // Backward-compatible export for Nanded City neighborhood chips
  const NANDED_CITY_WARDS = TALUKA_WARDS["Nanded"];

  const esc = (v) =>
    String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function getWardsForTaluka(taluka) {
    const clean = String(taluka || "Nanded").trim().toLowerCase();
    for (const [k, list] of Object.entries(TALUKA_WARDS)) {
      if (k.toLowerCase() === clean) return list;
    }
    return TALUKA_WARDS["Nanded"];
  }

  function wardLabel(w) {
    return `${w.code} — ${w.name}`;
  }

  function buildDistrictSvg(countsByTaluka, selectedTaluka, selectedWard, layers, is3D, exploded) {
    const hasSel = Boolean(selectedTaluka);
    const maxTotal = Math.max(1, ...TALUKA_DATA.map((t) => Number((countsByTaluka[t.name] || {}).total || 0)));

    const shadowGroup = TALUKA_DATA.map((t) =>
      `<path d="${t.path}" fill="#0F292E" transform="translate(8,14)" />`
    ).join("");

    const talukaGroups = TALUKA_DATA.map((t) => {
      const stat = countsByTaluka[t.name] || { total: 0, open: 0, resolved: 0, high_risk_count: 0 };
      const isSelected = selectedTaluka && selectedTaluka.toLowerCase() === t.name.toLowerCase();
      let fill = t.color;
      if (layers.heatmap) {
        const ratio = Number(stat.total || 0) / maxTotal;
        fill = Number(stat.high_risk_count || 0) > 0
          ? "#EF4444"
          : ratio > 0.65 ? "#F97316" : ratio > 0.25 ? "#F59E0B" : ratio > 0 ? "#0A8F83" : "#64748B";
      } else if (isSelected) {
        fill = "#F59E0B";
      }
      const stroke = isSelected ? "#FFFFFF" : (layers.boundaries ? "#FFFFFF" : fill);
      const strokeW = isSelected ? 3.2 : (layers.boundaries ? 1.8 : 0.6);
      const fillOp = isSelected ? 0.96 : (layers.heatmap ? 0.85 : 0.78);
      const sepY = is3D ? -22 : -14;
      const sepX = isSelected && t.explodeDx ? Math.round(t.explodeDx * 0.25) : 0;
      const styleVars = `--nn-exp-x:${t.explodeDx}px;--nn-exp-y:${t.explodeDy}px;--nn-sep-x:${sepX}px;--nn-sep-y:${sepY}px;`;
      const shortName = t.name === "Himayatnagar" ? "Himayatnagar" : (t.isCity ? "Nanded City" : t.name);
      const lblY = t.name === "Mudkhed" ? t.cy + 4 : t.cy + 3;
      const showWardDot = layers.pins && (t.isCity || isSelected);
      return `
        <g class="nn-taluka-group ${isSelected ? "nn-taluka-selected" : ""}" data-taluka="${esc(t.name)}" style="${styleVars}" role="button" tabindex="0" aria-label="Select ${esc(t.name)} Taluka">
          <path class="nn-taluka-extrude" d="${t.path}" fill="#0F292E" transform="translate(${isSelected ? 5 : 3},${isSelected ? 10 : 6})"></path>
          <path d="${t.path}" fill="${fill}" fill-opacity="${fillOp}" stroke="${stroke}" stroke-width="${strokeW}" stroke-linejoin="round"></path>
          ${isSelected ? `<circle class="nn-beacon-ring" cx="${t.cx}" cy="${t.cy}" r="10" fill="none" stroke="#FEF08A" stroke-width="2.5"></circle>` : ""}
          ${showWardDot ? `<circle cx="${t.cx}" cy="${t.cy - 10}" r="${t.isCity ? 5.5 : 4.5}" fill="#FFFFFF" stroke="#0F292E" stroke-width="1.8"></circle>` : ""}
          <text x="${t.cx}" y="${lblY}" text-anchor="middle" font-size="${t.isCity ? "12" : (t.name === "Himayatnagar" ? "9.2" : "10.5")}" font-weight="${isSelected || t.isCity ? "800" : "700"}" class="nn-map-label">${esc(shortName)}</text>
          ${stat.total > 0 ? `<g transform="translate(${t.cx + 22},${t.cy - 14})"><rect x="-10" y="-8" width="20" height="15" rx="7.5" fill="${Number(stat.high_risk_count || 0) > 0 ? "#EF4444" : "#0F292E"}"></rect><text x="0" y="3" text-anchor="middle" font-size="8.5" font-weight="700" fill="#FFFFFF" font-family="JetBrains Mono, monospace">${stat.total}</text></g>` : ""}
        </g>`;
    }).join("");

    const bordersLayer = layers.borders ? `
      <g opacity="0.72" pointer-events="none">
        <text x="58" y="185" font-size="12" class="nn-neighbor-label">HINGOLI</text>
        <text x="302" y="102" font-size="12" class="nn-neighbor-label">YAVATMAL</text>
        <text x="20" y="346" font-size="11.5" class="nn-neighbor-label">PARBHANI</text>
        <text x="32" y="618" font-size="11.5" class="nn-neighbor-label">LATUR</text>
        <text x="458" y="458" font-size="12.5" class="nn-neighbor-label">TELANGANA</text>
        <text x="108" y="726" font-size="11.5" class="nn-neighbor-label">KARNATAKA</text>
      </g>` : "";

    const riversLayer = layers.rivers ? `
      <g pointer-events="none">
        <!-- Godavari River (West to East across Nanded -> Dharmabad -> Telangana) -->
        <path d="M 122,366 Q 168,354 218,386 T 346,458 T 448,504" fill="none" stroke="#0EA5E9" stroke-opacity="0.45" stroke-width="5" stroke-linecap="round"></path>
        <path class="nn-river-flow" d="M 122,366 Q 168,354 218,386 T 346,458 T 448,504" fill="none" stroke="#BAE6FD" stroke-width="2" stroke-linecap="round"></path>
        <text x="218" y="405" font-size="9.5" font-style="italic" font-weight="700" fill="#0369A1" class="nn-map-label">Godavari River</text>
        <!-- Penganga Northern Border River -->
        <path d="M 382,78 Q 465,36 592,48" fill="none" stroke="#0EA5E9" stroke-opacity="0.4" stroke-width="4" stroke-linecap="round"></path>
        <path class="nn-river-flow" d="M 382,78 Q 465,36 592,48" fill="none" stroke="#BAE6FD" stroke-width="1.6" stroke-linecap="round"></path>
        <text x="458" y="20" font-size="9" font-style="italic" font-weight="700" fill="#0369A1" class="nn-map-label">Penganga River</text>
      </g>` : "";

    const roadsLayer = layers.roads ? `
      <g pointer-events="none" opacity="0.88">
        <!-- SH-78 Mahur -> Kinwat corridor -->
        <path d="M 442,68 L 520,86 L 548,148 L 544,218 L 418,262" fill="none" stroke="#F59E0B" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>
        <!-- SH-104 Bhokar -> Umri -> Biloli -> Degloor -->
        <path d="M 316,228 L 336,340 L 296,440 L 266,548 L 262,642" fill="none" stroke="#F59E0B" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>
        <!-- Major Road Nanded -> Ardhapur -> Hadgaon / Nanded -> Loha -> Kandhar / Nanded -> Mudkhed -> Bhokar -->
        <path d="M 162,354 L 194,296 L 284,228 M 162,354 L 122,438 L 146,502 M 162,354 L 238,362 L 336,340" fill="none" stroke="#FFFFFF" stroke-opacity="0.72" stroke-width="2" stroke-linecap="round"></path>
        <!-- Railway Line (Purna -> Nanded -> Mudkhed -> Bhokar -> Himayatnagar -> Kinwat) -->
        <path d="M 98,350 L 162,354 L 238,362 L 336,340 L 395,252 L 544,190" fill="none" stroke="#1E293B" stroke-opacity="0.75" stroke-width="1.8" stroke-dasharray="6 4"></path>
        <!-- South Railway Spur Mudkhed -> Dharmabad -> Nizamabad -->
        <path d="M 238,362 L 306,412 L 372,465 L 430,492" fill="none" stroke="#1E293B" stroke-opacity="0.72" stroke-width="1.8" stroke-dasharray="6 4"></path>
      </g>` : "";

    const wardBadgeOverlay = (layers.pins && selectedWard)
      ? `<g transform="translate(18, 706)" pointer-events="none">
          <rect x="0" y="0" width="265" height="34" rx="10" fill="#0F292E" fill-opacity="0.9"></rect>
          <text x="12" y="21" font-size="11.5" font-weight="700" fill="#99F6E4" font-family="Inter, sans-serif">Selected Ward: ${esc(selectedWard)}</text>
        </g>`
      : "";

    return `
      <svg viewBox="0 0 640 760" class="w-full h-auto max-h-[500px] select-none ${hasSel ? "nn-map-has-selection" : ""} ${exploded ? "nn-map-exploded" : ""}" role="img" aria-label="Interactive 2D and 3D Nanded District Map with 16 Talukas and Wards">
        <g class="nn-base-shadow">${shadowGroup}</g>
        ${bordersLayer}
        ${talukaGroups}
        ${riversLayer}
        ${roadsLayer}
        <!-- Compass Rose -->
        <g transform="translate(592, 54)" opacity="0.85" pointer-events="none">
          <circle cx="0" cy="0" r="19" fill="rgba(15,41,46,0.08)" stroke="#0A8F83" stroke-opacity="0.45" stroke-width="1.2"></circle>
          <path d="M 0,-14 L 4.5,0 L 0,-4 L -4.5,0 Z" fill="#0A8F83"></path>
          <text x="0" y="-21" text-anchor="middle" font-size="10" font-weight="800" class="nn-map-label">N</text>
        </g>
        ${wardBadgeOverlay}
      </svg>`;
  }

  function renderInteractiveMap(container, opts = {}) {
    if (!container) return;
    const statsMap = opts.talukaStats || {};
    let selectedTaluka = opts.selectedTaluka || "Nanded";
    let selectedLocality = opts.selectedLocality || "";
    const showAction = Boolean(opts.showActionButton);
    const showClear = Boolean(opts.showClearLocation);
    const onSelect = typeof opts.onSelect === "function" ? opts.onSelect : null;
    const onClear = typeof opts.onClear === "function" ? opts.onClear : null;

    let is3D = opts.default3D !== false;
    let exploded = false;
    let rotZ = -6;
    const layers = {
      boundaries: true,
      rivers: true,
      roads: true,
      pins: true,
      heatmap: false,
      borders: true
    };

    container.innerHTML = `
      <div class="bg-surface-card border border-outline rounded-xl p-4 sm:p-6 flex flex-col gap-4 shadow-sm">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <span class="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-mono text-label-sm">Nanded District GIS • 2D/3D • 16 Talukas &amp; Separate Wards</span>
            <h2 class="font-headline text-headline-md text-on-surface mt-1">${esc(opts.title || "Nanded District 2D / 3D Interactive Map")}</h2>
          </div>
          <div class="flex flex-wrap items-center gap-1.5">
            <div class="inline-flex rounded-lg border border-outline bg-surface p-0.5" role="group" aria-label="Map Dimension Toggle">
              <button type="button" data-nn-dim="2d" class="px-3 py-1 rounded-md text-label-sm font-label transition-colors">2D Flat</button>
              <button type="button" data-nn-dim="3d" class="px-3 py-1 rounded-md text-label-sm font-label transition-colors">3D Relief</button>
            </div>
            <button type="button" data-nn-explode class="px-3 py-1.5 rounded-lg border border-outline-strong bg-surface text-label-sm font-label hover:border-primary">Explode All</button>
            <div class="inline-flex items-center gap-1" data-nn-tilt-wrap>
              <button type="button" data-nn-rot="-1" class="px-2 py-1.5 rounded-lg border border-outline bg-surface text-label-sm" title="Rotate Left">◀ Tilt</button>
              <button type="button" data-nn-rot="0" class="px-2 py-1.5 rounded-lg border border-outline bg-surface text-label-sm" title="Reset Angle">Reset</button>
              <button type="button" data-nn-rot="1" class="px-2 py-1.5 rounded-lg border border-outline bg-surface text-label-sm" title="Rotate Right">Tilt ▶</button>
            </div>
          </div>
        </div>

        <!-- Layer Toggles -->
        <div class="flex flex-wrap items-center gap-1.5 pb-1 border-b border-outline" data-nn-layers>
          <span class="text-label-sm font-label text-on-surface-variant mr-1">Layers:</span>
          <button type="button" data-nn-layer="boundaries" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Boundaries</button>
          <button type="button" data-nn-layer="rivers" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Rivers</button>
          <button type="button" data-nn-layer="roads" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Highways &amp; Rail</button>
          <button type="button" data-nn-layer="pins" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Wards &amp; Pins</button>
          <button type="button" data-nn-layer="heatmap" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Live Heatmap</button>
          <button type="button" data-nn-layer="borders" class="nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border">Borders</button>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div class="lg:col-span-7 border border-outline rounded-xl p-2 sm:p-3 nn-map-stage ${is3D ? "nn-map-3d" : ""}" data-nn-stage>
            <div class="nn-map-plane" data-nn-svg-host></div>
          </div>

          <div class="lg:col-span-5 flex flex-col gap-3">
            <input type="search" data-nn-map-search placeholder="Search 16 talukas or any ward (e.g. Vazirabad, Kinwat)..." class="w-full px-3.5 py-2 rounded-lg bg-surface border border-outline-strong text-body-md text-on-surface focus:border-primary focus:ring-1 focus:ring-primary">

            <div class="p-3 rounded-lg bg-primary-container/60 border border-outline flex flex-col gap-1" data-nn-selected-card></div>

            <!-- Separate List 1: All 16 Talukas -->
            <div>
              <div class="flex items-center justify-between mb-1.5">
                <span class="text-label-sm font-label text-on-surface-variant">1. Talukas List (16 Nanded Talukas)</span>
                ${showClear ? `<button type="button" data-nn-clear class="text-label-sm font-label text-primary hover:underline">All Locations</button>` : ""}
              </div>
              <div class="grid grid-cols-2 gap-1.5 max-h-44 overflow-y-auto pr-1" data-nn-taluka-list></div>
            </div>

            <!-- Separate List 2: Wards inside Selected Taluka -->
            <div>
              <div class="flex items-center justify-between mb-1.5">
                <span class="text-label-sm font-label text-on-surface-variant" data-nn-ward-heading>2. Wards in ${esc(selectedTaluka)}</span>
                <span class="font-mono text-[11px] text-on-surface-variant" data-nn-ward-count></span>
              </div>
              <div class="grid grid-cols-1 gap-1 max-h-44 overflow-y-auto pr-1" data-nn-wards-list></div>
            </div>

            ${showAction ? `<a href="/submit?taluka=Nanded" data-nn-map-cta class="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-primary text-on-primary font-label text-label-lg hover:bg-primary-highlight transition-transform hover:-translate-y-0.5"><span class="material-symbols-outlined text-[18px]">add_location_alt</span><span>Report Issue in Nanded</span></a>` : ""}
          </div>
        </div>
      </div>`;

    const stage = container.querySelector("[data-nn-stage]");
    const svgHost = container.querySelector("[data-nn-svg-host]");
    const searchEl = container.querySelector("[data-nn-map-search]");
    const selCard = container.querySelector("[data-nn-selected-card]");
    const wardHeading = container.querySelector("[data-nn-ward-heading]");
    const wardCount = container.querySelector("[data-nn-ward-count]");
    const wardsBox = container.querySelector("[data-nn-wards-list]");
    const listBox = container.querySelector("[data-nn-taluka-list]");
    const ctaLink = container.querySelector("[data-nn-map-cta]");
    const explodeBtn = container.querySelector("[data-nn-explode]");
    const tiltWrap = container.querySelector("[data-nn-tilt-wrap]");

    function syncToolbar() {
      container.querySelectorAll("[data-nn-dim]").forEach((b) => {
        const active = (b.dataset.nnDim === "3d") === is3D;
        b.className = active
          ? "px-3 py-1 rounded-md text-label-sm font-label bg-primary text-on-primary shadow-sm"
          : "px-3 py-1 rounded-md text-label-sm font-label text-on-surface-variant hover:text-on-surface";
      });
      if (stage) {
        stage.classList.toggle("nn-map-3d", is3D);
        stage.style.setProperty("--nn-rot-z", `${rotZ}deg`);
      }
      if (tiltWrap) tiltWrap.style.opacity = is3D ? "1" : "0.4";
      if (explodeBtn) {
        explodeBtn.className = exploded
          ? "px-3 py-1.5 rounded-lg border border-primary bg-primary text-on-primary text-label-sm font-label"
          : "px-3 py-1.5 rounded-lg border border-outline-strong bg-surface text-label-sm font-label hover:border-primary";
        explodeBtn.textContent = exploded ? "Join Talukas" : "Explode All";
      }
      container.querySelectorAll("[data-nn-layer]").forEach((b) => {
        const on = Boolean(layers[b.dataset.nnLayer]);
        b.className = on
          ? "nn-layer-pill px-2.5 py-1 rounded-full text-label-sm font-label border border-primary bg-primary-container text-on-primary-container"
          : "nn-layer-pill px-2.5 py-1 rounded-full text-label-sm border border-outline bg-surface text-on-surface-variant hover:border-primary";
      });
    }

    function draw(filter = "") {
      syncToolbar();
      if (svgHost) {
        svgHost.innerHTML = buildDistrictSvg(statsMap, selectedTaluka, selectedLocality, layers, is3D, exploded);
      }
      const tMeta = TALUKA_DATA.find((t) => t.name.toLowerCase() === selectedTaluka.toLowerCase()) || TALUKA_DATA[5];
      const st = statsMap[tMeta.name] || { total: 0, open: 0, resolved: 0, high_risk_count: 0 };
      if (selCard) {
        selCard.innerHTML = `
          <div class="flex items-center justify-between gap-2">
            <span class="font-title text-title-md text-on-surface">${esc(tMeta.name)}${selectedLocality ? " • " + esc(selectedLocality) : ""}</span>
            <span class="font-mono text-label-sm px-2 py-0.5 rounded-full bg-surface-card border border-outline">${esc(tMeta.lat)}, ${esc(tMeta.lon)}</span>
          </div>
          <span class="text-label-sm text-on-surface-variant">${esc(tMeta.tag)} • ${esc(tMeta.mr)} • ${st.open} open / ${st.resolved} resolved (${st.total} total)</span>`;
      }
      if (ctaLink) {
        const qp = new URLSearchParams({ taluka: tMeta.name });
        if (selectedLocality) qp.set("locality", selectedLocality);
        ctaLink.href = `/submit?${qp.toString()}`;
        const sp = ctaLink.querySelector("span:last-child");
        if (sp) sp.textContent = `Report Issue in ${tMeta.name}${selectedLocality ? " (" + selectedLocality + ")" : ""}`;
      }

      const q = filter.trim().toLowerCase();
      // Separate Talukas list
      if (listBox) {
        const filtered = TALUKA_DATA.filter((t) => {
          if (!q) return true;
          if (t.name.toLowerCase().includes(q) || t.tag.toLowerCase().includes(q) || t.mr.includes(q)) return true;
          return getWardsForTaluka(t.name).some((w) => `${w.code} ${w.name} ${w.note}`.toLowerCase().includes(q));
        });
        listBox.innerHTML = filtered.map((t) => {
          const s = statsMap[t.name] || { total: 0 };
          const active = t.name.toLowerCase() === selectedTaluka.toLowerCase();
          return `<button type="button" data-nn-tal="${esc(t.name)}" class="px-2.5 py-2 rounded-lg text-left border text-label-sm flex items-center justify-between gap-1 transition-all ${active ? "bg-primary text-on-primary border-primary shadow-sm scale-[1.01]" : "bg-surface border-outline text-on-surface hover:border-primary"}">
            <span class="truncate font-label flex items-center gap-1.5"><span class="w-2 h-2 rounded-full shrink-0" style="background:${active ? "#FEF08A" : t.color}"></span>${esc(t.isCity ? "Nanded City" : t.name)}</span>
            <span class="font-mono text-[11px] opacity-85">${s.total}</span>
          </button>`;
        }).join("");
        listBox.querySelectorAll("[data-nn-tal]").forEach((b) => {
          b.addEventListener("click", () => {
            selectedTaluka = b.dataset.nnTal;
            selectedLocality = "";
            draw(searchEl?.value || "");
            if (onSelect) onSelect(selectedTaluka, selectedLocality);
          });
        });
      }

      // Separate Wards list for selected taluka
      const wardsAll = getWardsForTaluka(tMeta.name);
      const wardsFiltered = wardsAll.filter((w) => !q || `${w.code} ${w.name} ${w.note}`.toLowerCase().includes(q) || tMeta.name.toLowerCase().includes(q));
      if (wardHeading) wardHeading.textContent = `2. Wards in ${tMeta.name} (Separate List)`;
      if (wardCount) wardCount.textContent = `${wardsFiltered.length} wards`;
      if (wardsBox) {
        wardsBox.innerHTML = wardsFiltered.map((w) => {
          const fullVal = w.name;
          const active = selectedLocality && (selectedLocality.toLowerCase() === w.name.toLowerCase() || selectedLocality.toLowerCase() === wardLabel(w).toLowerCase());
          return `<button type="button" data-nn-ward="${esc(fullVal)}" class="w-full px-3 py-2 rounded-lg text-left border text-label-sm flex items-center justify-between gap-2 transition-colors ${active ? "bg-primary text-on-primary border-primary shadow-sm" : "bg-surface border-outline text-on-surface hover:border-primary"}">
            <span class="flex items-center gap-2 min-w-0">
              <span class="px-1.5 py-0.5 rounded font-mono text-[10px] ${active ? "bg-white/20 text-white" : "bg-primary-container text-on-primary-container"} shrink-0">${esc(w.code)}</span>
              <span class="font-label truncate">${esc(w.name)}</span>
            </span>
            <span class="text-[11px] opacity-80 truncate hidden sm:inline">${esc(w.note)}</span>
          </button>`;
        }).join("") || `<div class="p-2 text-label-sm text-on-surface-variant">No matching ward found.</div>`;
        wardsBox.querySelectorAll("[data-nn-ward]").forEach((b) => {
          b.addEventListener("click", () => {
            selectedLocality = b.dataset.nnWard;
            draw(searchEl?.value || "");
            if (onSelect) onSelect(selectedTaluka, selectedLocality);
          });
        });
      }

      if (svgHost) {
        svgHost.querySelectorAll(".nn-taluka-group").forEach((grp) => {
          const pick = () => {
            selectedTaluka = grp.dataset.taluka;
            selectedLocality = "";
            draw(searchEl?.value || "");
            if (onSelect) onSelect(selectedTaluka, selectedLocality);
          };
          grp.addEventListener("click", pick);
          grp.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
        });
      }
      if (window.NewNivaranI18n?.translateElement) {
        window.NewNivaranI18n.translateElement(container);
      }
    }

    container.querySelectorAll("[data-nn-dim]").forEach((b) => {
      b.addEventListener("click", () => {
        is3D = b.dataset.nnDim === "3d";
        draw(searchEl?.value || "");
      });
    });
    explodeBtn?.addEventListener("click", () => {
      exploded = !exploded;
      draw(searchEl?.value || "");
    });
    container.querySelectorAll("[data-nn-rot]").forEach((b) => {
      b.addEventListener("click", () => {
        const dir = Number(b.dataset.nnRot);
        if (dir === 0) rotZ = -6;
        else rotZ = Math.max(-28, Math.min(28, rotZ + dir * 7));
        syncToolbar();
      });
    });
    container.querySelectorAll("[data-nn-layer]").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.dataset.nnLayer;
        layers[k] = !layers[k];
        draw(searchEl?.value || "");
      });
    });
    container.querySelector("[data-nn-clear]")?.addEventListener("click", () => {
      selectedLocality = "";
      if (onClear) onClear();
      draw(searchEl?.value || "");
    });
    searchEl?.addEventListener("input", () => draw(searchEl.value));
    draw("");
  }

  function openPickerModal({ currentTaluka = "Nanded", currentLocality = "", talukaStats = {}, onSelect } = {}) {
    let modal = document.getElementById("nn-map-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "nn-map-modal";
      modal.className = "fixed inset-0 z-[75] bg-black/55 backdrop-blur-sm flex items-center justify-center p-4";
      document.body.appendChild(modal);
    }
    let chosenTal = currentTaluka || "Nanded";
    let chosenLoc = currentLocality || "";
    modal.innerHTML = `
      <div class="w-full max-w-5xl max-h-[92vh] overflow-y-auto bg-surface-card border border-outline rounded-2xl p-4 sm:p-6 flex flex-col gap-4 shadow-2xl">
        <div class="flex items-center justify-between gap-2">
          <h2 class="font-headline text-title-md sm:text-headline-md text-on-surface">Select Taluka &amp; Ward on 2D / 3D Nanded Map</h2>
          <button type="button" data-nn-modal-close class="px-3 py-1.5 rounded-lg border border-outline bg-surface text-label-sm hover:border-primary">Close</button>
        </div>
        <div data-nn-modal-body></div>
        <div class="flex justify-end gap-2 pt-2 border-t border-outline">
          <button type="button" data-nn-modal-close class="px-4 py-2 rounded-lg border border-outline text-label-lg">Cancel</button>
          <button type="button" data-nn-modal-confirm class="px-5 py-2 rounded-lg bg-primary text-on-primary font-label text-label-lg hover:bg-primary-highlight">Apply Location (${esc(chosenTal)}${chosenLoc ? " • " + esc(chosenLoc) : ""})</button>
        </div>
      </div>`;
    modal.classList.remove("hidden");

    const bodyEl = modal.querySelector("[data-nn-modal-body]");
    const confBtn = modal.querySelector("[data-nn-modal-confirm]");
    renderInteractiveMap(bodyEl, {
      selectedTaluka: chosenTal,
      selectedLocality: chosenLoc,
      talukaStats,
      title: "Tap Any Taluka to Separate & Choose Its Ward",
      onSelect: (t, l) => {
        chosenTal = t;
        chosenLoc = l;
        if (confBtn) confBtn.textContent = `Apply Location (${t}${l ? " • " + l : ""})`;
      }
    });

    modal.querySelectorAll("[data-nn-modal-close]").forEach((b) => b.addEventListener("click", () => modal.classList.add("hidden")));
    confBtn?.addEventListener("click", () => {
      modal.classList.add("hidden");
      if (typeof onSelect === "function") onSelect(chosenTal, chosenLoc);
    });
  }

  window.NewNivaranMap = {
    TALUKA_DATA,
    TALUKA_WARDS,
    NANDED_CITY_WARDS,
    getWardsForTaluka,
    renderInteractiveMap,
    openPickerModal
  };
})();
