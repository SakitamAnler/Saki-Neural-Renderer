<p align="right">
  <a href="docs/reply.md">Shot breakdown</a>　·　<a href="README.md" lang="zh-Hans">简体中文</a>
</p>

<h1 align="center">
  <a href="docs/reply.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/saki/layers-still.webp">
    <img src="assets/saki/layers.webp" width="100%" alt="NEURALRENDERER · The Reply. The original hair mesh, guides and strands, followed by skin, snowlight, a DLSS SR capture in Unreal and a close-up in Blender Cycles.">
  </picture></a>
</h1>

[**NEURALRENDERER**](https://github.com/SakitamAnler/Saki-Neural-Renderer) brings a shot from modeling in Blender to real-time playback in Unreal Engine. Follow the six shots of *The Reply*, or try the camera and hair examples with no character files.

## Quick start

Install Git and [Node.js 22.20+](https://github.com/vercel-labs/skills#quick-start). Run the following command in your project and open a new Codex session there.

~~~sh
npx skills add SakitamAnler/Saki-Neural-Renderer -a codex --skill "*" -y
~~~

Try all six skills in an [empty project](docs/skills.md#希望直接检查整套安装). Ask Codex to run the workshop and open the local review page.

> $saki Make both practice films. Use the new camera for one and the actual guide curves from the fringe study for the other. Open the review page.

- [**`$saki`**](#saki)　Plan, model, light and shoot a scene.
- [**`$saki-groom`**](#saki-groom)　Build hair from meshes and check the silhouette in motion.
- [**`$saki-performance`**](#saki-performance)　Direct gaze, facial animation and camera cuts.
- [**`$saki-nvidia`**](#saki-nvidia)　Test rendering and presentation on the target hardware.
- [**`$saki-verify`**](#saki-verify)　Cross-check deliveries against source files.
- [**`$test-movie-gen`**](#test-movie-gen)　Make a silent breakdown, loop and frame-by-frame review page.

<details>
<summary>Install one skill or run the tools locally</summary>

~~~sh
npx skills add SakitamAnler/Saki-Neural-Renderer -a codex --skill saki-groom
~~~

Each skill has a [standalone entry point](docs/skills.md). For the full toolset, use Python 3.11 or later in a checkout. The tutorials are in Chinese. Character files, hair caches and vendor runtimes stay local.

~~~sh
git clone https://github.com/SakitamAnler/Saki-Neural-Renderer.git
cd Saki-Neural-Renderer
python -B tools/try_skills.py --out Artifacts/first
python -B saki.py check
~~~

</details>

## Saki

<p align="center"><a href="docs/workflow.md"><img src="assets/saki/valley.webp" width="740" alt="A bell and a distant tower in the same sightline."></a></p>

~~~text
$saki Stage a winter scene with this character. She watches a distant tower.
Light its windows one by one and show the shot running in Unreal.
~~~

[Workflow](docs/workflow.md) · [Modeling](docs/modeling.md) · [Lighting](docs/lighting.md) · [Skill](skills/saki/)

## Saki Groom

<p align="center"><a href="docs/saki-groom.md"><img src="assets/saki-groom/front.webp" width="740" alt="Original polygon hair on the left and strand groom on the right."></a></p>

The original hair mesh is on the left. The six strand groups are on the right. Both portraits use the same camera, face and lights.

~~~text
$saki-groom Keep the silhouette. Check the roots, bangs and ponytail.
Compare a front view before and after importing the groom into UE.
~~~

[Hair workflow](docs/saki-groom.md) · [Full comparison](assets/saki-groom/front.webp) · [Practice mesh](skills/saki-groom/examples/fringe.json) · [Skill](skills/saki-groom/)

## Saki Performance

<p align="center">
  <a href="docs/reply.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/saki-performance/chime-still.webp">
    <img src="assets/saki-performance/chime.webp" width="740" alt="Focus moves from the red tassel to Feixue's eyes.">
  </picture></a>
</p>

*The Reply* uses hand-keyed acting. MetaHuman Animator runs in separate audio and monocular tests.

~~~text
$saki-performance Have her hear the bell, look up, then recognize the signal.
Let me watch the reaction without sound.
~~~

[Shot breakdown](docs/reply.md) · [Shape key transfer](skills/saki-performance/references/curves.md) · [Skill](skills/saki-performance/)

## Saki NVIDIA

<p align="center">
  <a href="assets/saki-nvidia/cycles-226.webp"><img src="assets/saki-nvidia/cycles-226.webp" width="49%" alt="Frame 226 in Cycles using OptiX."></a>
  <a href="assets/saki-nvidia/ue-226.webp"><img src="assets/saki-nvidia/ue-226.webp" width="49%" alt="Frame 226 in Unreal Engine 5.9 with DLSS Super Resolution."></a>
</p>

Blender Cycles on the left, UE 5.9 on the right. A separate foreground test recorded DLSS Super Resolution and 2× Frame Generation. DLSS 5 neural rendering awaits verification.

~~~text
$saki-nvidia Test native output, Super Resolution and 2× Frame Generation.
Record what actually runs in each mode.
~~~

[Setup](docs/nvidia.md) · [Presentation test](skills/saki-nvidia/references/present.md) · [Skill](skills/saki-nvidia/)

## Saki Verify

<p align="center">
  <a href="docs/film.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/camera.png">
    <img src="docs/media/focus.webp" width="670" alt="A four-second camera study with a focus pull and an orbit.">
  </picture></a>
</p>

~~~text
$saki-verify Align the two takes, identify the first frame that flickers,
and show matching frames side by side.
~~~

[Verification](skills/saki-verify/features/artifacts.md) · [Results](docs/verification.md) · [Compare](docs/compare.md) · [Temporal test](docs/temporal.md) · [Skill](skills/saki-verify/)

## Test Movie Gen

<p align="center">
  <a href="skills/test-movie-gen/references/production.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/test-movie-gen/windbell-still.webp">
    <img src="assets/test-movie-gen/windbell.webp" width="740" alt="Windbell breakdown from clay and silk to gilding, snowlight and a focus pull.">
  </picture></a>
</p>

Start with a windbell built entirely in Blender. Reuse the motion and timing with your own scene or matching image sequences.

~~~text
$test-movie-gen Make a silent WINDBELL film with the included scene.
Hold the layers apart long enough to read them, then settle back into the shot.
Deliver a looping preview and a master with frame controls.
~~~

[Production guide](skills/test-movie-gen/references/production.md) · [Opening film recipe](skills/test-movie-gen/examples/reply.json) · [Skill](skills/test-movie-gen/)

---

[Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md)
