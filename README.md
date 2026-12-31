# Temple

Walk through the Tabernacle and Solomon's Temple in your browser. Search any item or verse, see how each size is known, or play a small adventure with the people who built them.

No drawing or remains of either building survive. This is a reconstruction, and it marks every place where the text runs out:

| Mark | Meaning |
|---|---|
| ● Stated | A verse gives it |
| ▲ Inferred | Follows from verses, geometry or an ancient source |
| ◇ Conjecture | A reasoned guess, because the text is silent |

## Run it

```bash
npm install
npm run dev        # explorer and game
npm test           # sizes, counts, positions, search, verses, game story
npm run build      # static site in dist/ (needs a web server; it will not open from file://)
```

## Three ways to look

- **Photoreal:** path-traced panoramas from fixed viewpoints, laid back over the measured model. The views above the Temple look over the living city. They are renders, not photographs.
- **Model:** the live 3D model. Peel off the coverings, cut a section, change the time of day or the cubit length.
- **Walk:** move through it yourself.

Beside the Tabernacle, **Into the camp** takes you to the wilderness of Sinai, among the tents of the tribes, with people, flocks and hearths. Numbers 2 says which tribe camped where; the ways, the people and the number of tents are invented, and the page says so.

Beside the Temple, **Into the city** takes you back to about 950 BC, into a crowded street of Jerusalem on the way to the feast, with donkeys, sheep and goats among the people. The text gives no plan of the city, so its streets, houses, people and animals are invented, and the page says so.

## For AI agents

| Tool | Use |
|---|---|
| `npm run mcp` | MCP server over stdio: search, read an item with its verses, measure any part |
| WebMCP | The open page registers its tools with browsers that support the draft standard |
| `npm run export` | GLB files with the id, part and verse of every node, plus a table of sizes |
| `npm run verify:blender` | Blender opens the exported GLB and measures it again, without using this code |

New computer, or picking the project up again? Start with [docs/HANDOVER.md](docs/HANDOVER.md).

Agents changing the project should read [AGENT.md](AGENT.md) first.

## Where things are

| Folder | Holds |
|---|---|
| `src/data` | Every item: sizes, verses, disputes, sources |
| `src/model` | Geometry built from those sizes, in cubits |
| `src/app` | The page |
| `src/game` | The story, the jobs and the people |
| `studio` | Blender scripts for the sculpted parts, materials and renders |
| `data/scripture.json` | World English Bible text of every cited chapter |
| `docs` | [How it was reconstructed](docs/RECONSTRUCTION.md), [research notes](docs/RESEARCH.md) |

## Credits

Scripture: World English Bible, public domain. Scans and base meshes: listed with their licences in `studio/CREDITS.json`. Fonts: SIL Open Font License, in `src/app/fonts`. The people in the game speak lines written for it. When they quote scripture, the words are exact and carry their reference.
