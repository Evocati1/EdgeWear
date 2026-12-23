# EdgeWear

A small Blender add-on for procedural edge wear on hard-surface meshes. It finds sharp edges from face angles and pushes vertices inward with a sparse 3D noise mask, so the damage is real geometry rather than a material effect.

![Cube with EdgeWear applied](preview/before_after.png)

Left: original cube. Right: default settings.

## Requirements

Blender 5.3 (tested on 5.3.1). No extra Python packages.

## Install

1. Download `release/EdgeWear-0.5.0.zip`.
2. In Blender, open **Edit > Preferences > Get Extensions**.
3. Open the menu in the top-right corner and choose **Install from Disk**.
4. Pick the zip and make sure EdgeWear is enabled.

## Use

Select a mesh object in Object Mode. Press **N** in the 3D viewport, open the **EdgeWear** tab and click **Add Edge Wear**.

The settings live on a Geometry Nodes modifier, so they stay editable. Toggle the modifier's viewport button to compare, or remove it to get the original mesh back.

There is a small demo scene in `demo/EdgeWear.blend`.

### Settings

| Setting | Default | What it does |
|---|---:|---|
| Strength | 0.06 | Maximum depth pushed into an edge |
| Wear Range | 0.25 | How far from sharp edges dents can appear |
| Noise Size | 0.35 | Size of the dents; larger is broader |
| Angle Threshold | 30° | Minimum angle between faces for an edge to count as sharp |
| Roundness | 0.08 | Smooths vertex positions to take the point off corners; 0 disables it |

## Notes

- The input mesh must be closed. Open or non-manifold meshes are rejected before a modifier is added.
- Subdivision is fixed at level 4. It is meant for simple low-poly meshes; dense meshes will get heavy quickly.
- Strength can be pushed up to 0.5, but big values can fold faces at tight corners. If faces start turning red in the Face Orientation overlay, lower Strength or Wear Range.
- Roundness is position smoothing, not a bevel modifier. It only changes existing vertices and can soften curved surfaces too.
- Concave edges are treated the same as convex ones.
- There is no vertex group protection, seed or bake button. You can apply the modifier from Blender's modifier menu.

Tested on Blender 5.3.1 on Windows.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
