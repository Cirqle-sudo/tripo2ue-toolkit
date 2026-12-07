\# Tripo to UE Toolkit



A modular Blender 5.2+ add-on that automates the 3D asset pipeline from AI-generated meshes (such as Tripo 3D) to production-ready Unreal Engine 5 assets.



!\[UE5 Showcase](docs/ue5\_showcase.jpg)



\## Why This Tool?



Raw AI-generated 3D meshes often suffer from dense triangle soup topology, inconsistent scales, off-center pivots, fragmented UVs, and missing collision hulls. \*\*Tripo to UE Toolkit\*\* wraps the entire cleanup, baking, collision, and export pipeline into a clean 5-stage sidebar panel—supporting both heavy high-poly props and clean-topology Smart Meshes.



\## Key Features



1\. \*\*Asset Inspection \& UE5 Normalization\*\*

&#x20;  - Live inspection of polygon count, real-world height (meters), and rotation mode.

&#x20;  - Standardizes naming (`SM\_\*`), applies rotation/scale, scales to exact target height, and snaps the pivot to the bottom center at world origin `(0, 0, 0)`.

2\. \*\*Non-Destructive Low-Poly Generation\*\*

&#x20;  - Automatically duplicates and hides an intact `\*\_High` backup mesh.

&#x20;  - Welds duplicate vertices, decimates to target polycount, clears custom split normals, and applies smooth shading.

3\. \*\*Auto Smart UV Unwrapping\*\*

&#x20;  - Converts coplanar triangles to quads prior to Smart UV Projection for cleaner island layouts and adjustable bleed margins.

4\. \*\*Multi-Pass Cycles PBR Baking (Emission Passthrough)\*\*

&#x20;  - Triangulates low-poly geometry and bakes 1K / 2K / 4K \*\*Normal\*\*, \*\*BaseColor\*\*, \*\*Metallic\*\*, and \*\*Roughness\*\* maps.

&#x20;  - Uses an emission-shader passthrough with `try...finally` restoration to extract clean PBR channels without modifying the original high-poly materials.

5\. \*\*Automated `UCX\_` Collision \& UE5 Export\*\*

&#x20;  - Generates strictly convex, ultra-low-poly collision hulls using a `Convex Hull → Limited Dissolve → Convex Hull` workflow following Unreal Engine's `UCX\_` naming convention.

&#x20;  - Exports UE5-ready `.fbx` (`-Y` forward, `Z` up, face smoothing groups) bundled with `UCX\_` collision and lossless `.png` textures in one click.



!\[Blender UI \& UCX Collision](docs/ui\_panel.jpg)



\## Two Production Workflows



Because each stage is modular, you can run the full pipeline or skip unnecessary steps depending on asset type:



| Workflow | Target Asset | Steps Used | Example Benchmark |

| :--- | :--- | :--- | :--- |

| \*\*Full Bake Pipeline\*\* | High-poly AI environment props | Normalize → Decimate → Auto UV → Bake PBR → UCX Collision → Export | `SM\_GothicLamp`: \*\*141,354 → 18,000 tris\*\*, 2.40 m, \*\*18-face `UCX\_`\*\*, 4x 2K PBR maps |

| \*\*Direct Smart Mesh Pipeline\*\* | Clean quad topology / character accessories | Normalize → Export | `SM\_HeroPouch`: clean quad mesh preserved, 0.20 m, direct FBX + texture extraction |



\## Installation (Blender 5.2+)



1\. Download `tripo2ue\_toolkit.py` from the \[Releases](../../releases) page.

2\. Open Blender and go to \*\*Edit → Preferences → Add-ons\*\*.

3\. Click the top-right dropdown (`v`) → \*\*Install from Disk...\*\* and select `tripo2ue\_toolkit.py`.

4\. Enable \*\*Object: Tripo to UE Toolkit\*\*.

5\. Press `N` in the 3D Viewport and open the \*\*Tripo2UE\*\* tab.



\## Roadmap (v1.1.0)



\- \[ ] Pivot placement toggle (`Bottom Center` for props / `Top Center` for hanging accessories \& sockets)

\- \[ ] Automated \*\*ORM\*\* (`Occlusion / Roughness / Metallic`) channel packing for Unreal Engine 5

\- \[ ] Optional `T\_<AssetName>\_` texture auto-renaming for Direct Pipeline exports

\- \[ ] DirectX (`-Y` Green channel) Normal map conversion toggle



\## License



Released under the \[MIT License](LICENSE).

