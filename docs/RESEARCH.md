# Research notes

Searched and read on 30 December 2026. "Read" means the page itself was opened. "Summary" means only a search summary was seen, so treat it as a lead.

## How to make accurate 3D models with agents (December 2026)

| Finding | Source | Seen |
|---|---|---|
| Agents that check only what they can see overrate their work. In CADAgentBench, success fell from 98.0% on visible checks to 70.0% at a hidden judge. | Liu et al. 2026, arXiv 2612.06015 | Read (abstract, part of the text) |
| In Parametric CAD Bench v3, 30.2% of trials scored zero, mostly for geometry. | Chen, Xia and Mao 2026, arXiv 2611.02659 | Read (abstract, part of the text) |
| Looking at renders of its own work moved part matching only from 0.526 to 0.542 in P3D-Bench. | Yang et al. 2026, arXiv 2606.11152 | Read (abstract, part of the text) |
| Survey of code-driven 3D modelling. | He et al. 2026, arXiv 2612.17181 | Read (abstract, part of the text) |

What this project does about it: sizes are parameters, tests measure the finished vertices, part counts are checked, a mirrored copy must fail, and Blender measures the exported file separately.

## Agent-ready tools

| Tool | Fact | Seen |
|---|---|---|
| Model Context Protocol | Latest named revision 2026-07-28. One server can serve old and new clients over stdio. | Read |
| WebMCP | W3C Community Group draft, 29 December 2026: `window.toolManager.registerTool`. Older posts that use `navigator.modelContext` are out of date. | Read |
| Blender Lab MCP server | Needs Blender 5.1 or later. It runs generated code without guards, so Blender advises a machine with no private data. | Summary (the page refused automated reading) |
| three.js | r188, 21 December 2026. Publishes `docs/llms.txt` for agents. | Read |

## How to make it look real

| Finding | Source | Seen |
|---|---|---|
| Real scenes combine several kinds of light: bake the fixed room, light moving things separately, add contact shadows. Path tracing suits photoreal stills. | three.js resources, *Global illumination* | Read |
| A floor's reflection cannot be baked for a moving camera. Baked twice, it "only looked right from the exact angle of the render". | Codrops, 25 November 2026 | Read |
| Path guiding helps "when a room is lit through a small door opening". It works only on a CPU. | Blender 5.3 Manual, *Sampling* | Read |
| A light tree cuts noise when there are many lamps. | Blender 5.3 Manual, *Sampling* | Read |
| An equirectangular camera covers 360 by 180 degrees and loses detail at the poles. | Blender 5.3 Manual, *Cameras* | Read |
| Bevel edges, vary roughness, keep real scale, use the AgX view transform. | Several vendor guides | Summary |
| Gold reflects about (1.0, 0.71, 0.31) in linear colour. | Adobe, *Metal material references* | Summary |

**Why fixed viewpoints.** The rooms are lined with gold, so most of what you see is reflection. Reflections cannot be baked for a free camera, and no browser traces them at this quality on a phone. So each standing point is path-traced in Blender Cycles as a full panorama. The page projects it back onto the measured model from the exact point where it was rendered. Standing still, you see the render itself. Moving between points, the model supplies the depth.

## The buildings

Sources for every part are in `src/data/`, with a note on how much of each was read. The main ones:

- *World English Bible* (public domain), for every cited verse
- Josephus, *Antiquities* 3 and 8
- Babylonian Talmud, Shabbat 98b and Menahot 28b, 96a and 98a-b; Rashi on Exodus
- Cross, F.M. on the *qerashim* as frames
- Garfinkel, Y. and Mumcuoglu, M. on recessed doorways and the Khirbet Qeiyafa shrine model
- Bloch-Smith, E. on the wheeled stands
