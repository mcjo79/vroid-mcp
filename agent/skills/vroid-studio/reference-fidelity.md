# Reference fidelity checklist (VRoid Studio)

How to make a VRoid character look like a reference illustration: outfits, hair, skin, make-up.
Distilled from *Atlas-Agent-Teams* `3d-design` roles (3d-analyst "reference analysis / colour
palette", texturer "material consistency") — MIT, MonumentalSystems — keeping only what our
`vroid` MCP tools can actually do. VRoid has no UV / PBR normal-map workflow: its editable
textures are 2D raster layers reached with `vroid_export_layer` / `vroid_import_layer`.

## 1. Read the reference first (before touching the model)

- One line per trait, in the user's words: silhouette, eyes (shape, lid, iris colour), brows, nose,
  mouth + lip make-up, hair (length, wave, fringe), each garment piece + trim/pattern, shoes, and
  what must be **excluded** (props, accessories).
- **Sample the palette** (PIL, on the reference image): skin cheek, hair, main fabric, trim,
  ribbon, skirt base + lines, socks, shoes.
- Take one `vroid_screenshot` at the same framing (`vroid_frame face|upper|body front`), sample the
  same spots and compare RGB. Numbers beat impressions: "cheek 250,235,222 vs 236,206,175 → too pale".

## 2. Where each trait lives in VRoid

| Trait | Where |
|---|---|
| Face silhouette | `Face/Face Shape`: `Level2FaceContour_*` (`ChinSlim`, `ChinSharp`, `MandibleSize`, `ChinRoundness`, `FacelineUp`, `ChinDown`, …) |
| Eye shape | `Face/Eye Surrounding`: `Level2Eye_EyeSizeX/Y`, `EyeRotateOuter/Inner`, `EyeJitome` (half-lid), `EyeDrooping`, `EyelidStraightUpper/Lower` |
| Eyes / brows / lashes / liner / lid | presets `VRoid/EyeSet`, `Face/Eyebrow`, `Face/Eyelash`, `Face/Eyeline`, `Face/Eyelid` |
| Iris colour | `Face/Iris`: `Level3Iris_LeftOverlayColor` / `RightOverlayColor` |
| Nose / mouth position & shape | `Face/Nose`: `Level2Nose_NoseWholeUp/Down`, `NoseUp/Down`, `NoseBig/Small`…; `Face/Mouth`: `Level2Mouth_MouthUp/Down` (vertical move), `MouthCornerUp/Down`, `LipsThick1Upper/Lower`, `MouthNarrow/Wide`… |
| Lip make-up | apply an `Overlay/Lip` preset (adds a group in `Look/Lip`), then `Level1Lip_OverlayColor`; blush = `Overlay/Cheek` preset |
| Skin tone | `Face/Face skin` and `Body/Body skin`: `Level1FaceSkin_MainColor` / `ShadowColor` (same for `BodySkin`), hex accepted |
| Garment shape | `vroid_get_item_params type=<Tops|Bottoms|…>` → `sliders` (0..100), set with `vroid_set_blendshape group=<gid> key=template:… value=…` |
| Garment colours / patterns | texture layers: `vroid_begin_clothing_edit` → `vroid_list_layers` → `vroid_recolor_layer` or export → PIL edit → `vroid_import_layer` |
| Hair colour | `vroid_begin_hair_edit material=<id>` → `vroid_list_hair_materials` textures' `layers` → `vroid_recolor_layer transferable="Base" …` |
| Ribbon, scarf, bow | `Clothing/AccessoryNeck` preset (e.g. 112 Pink Ribbon Bow) then recolour its layer |

Use `vroid_enter section category` to get exact keys/labels; change many values of one category in
one call with `vroid_set_params` (1..64 changes, one rebuild). **Paired sliders** reset each other:
setting `NoseWholeDown` clears `NoseWholeUp`; `MouthDown` clears `MouthUp`; same for `...Long/...Short`.
Read back after a paired change.

## 3. Shape: garment sliders do stretch

`vroid_get_item_params type=TransferableGroupType.N00.Level1.Tops` lists the sliders of the active
top. For Tops 023 (Navy Piped Blazer) the useful ones are in the `Model.N00.LongCoat.BlendShape.*`
family (`AllVolume`, `UnderLong`, `UnderShort`, `UnderWide`, `UnderTight`, `ArmLong`, `ArmWide00`…).
`UnderLong = 60` lengthened the blazer down to the hips (value 0..100). Slider keys look like
`template:Template_<hash>|BlendShape_BlendShape.<...>.UnderLong` — copy the exact key from the
`sliders` list; several templates can be listed, the one whose values are non-zero is the preset's
base shape. Always screenshot after a slider change.

## 4. Texture recipes that worked

- **Charcoal blazer + red piping, gold buttons kept** — export the *AdditionalClothingTemplate*
  layer (not the white `Tops` shirt layer), edit the PNG per pixel with PIL:
  gold (`r > b + 18 and r > 90`) → untouched; light (`L > 95`) → red scaled by `L/142`
  (`(176, 28, 36)`); dark → grey scaled by luminance. Re-import with the same
  transferable/image/node. Never re-encode to another size/mode.
- **Charcoal + red trim on the long custom blazer** (custom top, layers `Blazer B Closed` and
  `Collar Blazer B Closed`, 2048² images): neutral grey (`max-min <= 10`) → brick red scaled from
  grey `148` → **#863734** `(134,55,52)` (`r*.905, r*.372, r*.351`); gold (`r-b>45 and r>150`)
  untouched; beige → charcoal `int(L*.20+3)`. Same pass on `Blazer A Closed` / `Collar Blazer A
  Closed`. School crest: alpha-paste a cream shield (star + chevron, 64×76 px) at texture
  `(1188, 735)` of `Blazer B Closed` — inside the small upper chest pocket: welt ≈ x1150–1232,
  y668–702, its patch pocket below reaches y≈805. Re-import. 1240/706 = outside chest or above the
  pocket; 1195/757 was still ~20 px too low (the shield's tip poked below the pocket border).
  The shirt layer and the hidden necktie layers stay as they are. Ribbon red: `r=L*1.25, g=L*.51,
  b=L*.487` (+22% lighter bands every 4th 9 px diagonal). Skirt red muted: `new = old*.78 +
  L*.42` per channel.
- **Red tartan skirt** from the grey plaid: `vroid_recolor_layer` `mode=colorize`
  `r=.64 g=.13 b=.17 strength=.9` on the main `Bottoms` layer (keeps the plaid luminance).
- **Dark hair**: after `vroid_begin_hair_edit`, `recolor_layer mode=multiply` on the *Main*
  texture (`.34,.25,.24`) and the *Highlight* texture (`.42,.30,.30`) with the `Base` transferable.
  A new hairstyle can expose **several materials** (`vroid_list_hair_materials`): any whose textures
  answer `"texture is not editable yet"` needs its own `vroid_begin_hair_edit(material)` first,
  then recolor its layers too. Verify by exporting each Main layer and comparing mean RGB
  (here both materials ended at `(37,18,14)`).
- **Ribbon**: `colorize (.66,.10,.14) .9`, then `multiply (.72,.55,.55) .85` to deepen to burgundy.
- **Warm skin**: `MainColor #ECD0B2`, `ShadowColor #DBA885` on both FaceSkin and BodySkin.
- Edits stay inside VRoid's undo history; keep the original exported PNG next to the edited one.

- **Flyaway hair on the crown** — what reads as hair, not horns: apply `Hair/Ahoge` **500 « Short
  Curved Ahoge »** (one curved strand, group length ≈ 0.109 m) and `Hair/Hanege` **574 « Stray Hair
  Strand »** (6 strand groups, ≈ 0.05–0.21 m, visible from three-quarter/back). Both coexist (separate
  slots); `Hair/Ahoge Initial` = no ahoge. Scaling `Hanege 573` (Top Hair Strands) ×0.55 gave two
  symmetric loops that read as horns — avoid, or reshape the strand points. `vroid_scale_brush_hair
  group factor` changes all strands of a group; `vroid_clone_brush_hair` and
  `vroid_move_hair_strand_point` allow asymmetric variants. After undoing hair edits, check
  `vroid_list_hair_groups` (meanStrandLength, transferable prefix): an undo can roll back a whole
  batch, and applying `Ahoge 503` during a mixed undo state unexpectedly reset the haircut to long
  brown wavy hair — undo it.

- **Hair length through the brush groups**: `vroid_list_hair_groups` identifies blocks by
  transferable prefix — `9193` = 21 back groups (0.19–0.44 m), `f0b2` = 4 side locks (~0.36 m),
  `70dd` = 15 fringe groups (0.16–0.29 m), `8251` = ahoge (3 strands after sculpting), `933d` =
  Hanege 574. `vroid_scale_brush_hair factor` scales one group from its root (>1 lengthens).
  ×1.2 then ×1.12 (total ×1.344) on **9193 + f0b2 only** gave a shoulder-length wavy silhouette
  close to the reference; leave the fringe `70dd` untouched so the bangs keep their length.
- **Sculpting one strand by its control points**: `vroid_get_hair_strand_points` returns 6 points
  in head-local metres (index 0 = root, 5 = tip, plus normal/uv).
  `vroid_duplicate_hair_strand dx,dy,dz` returns `newStrand` (offsets: −0.026/−0.004/−0.006 for a
  left wisp, +0.027/−0.007/+0.004 for a right one, same source strand). Then move indices 1..5 with
  `vroid_move_hair_strand_point`: left wisp short and swept left (tip x≈−0.040, y≈0.016 vs root
  −0.0226), right wisp longer and drooping out (tip x≈0.083, y≈0.023). Sculpting gives asymmetric
  strands; `vroid_scale_brush_hair` afterwards re-checks lengths via `meanStrandLength`.
- **Say the length out loud**: after such edits compare head-top→tip vs chin: the reference's hair
  falls ~1/3 of the head height below the chin; don't leave it at a short bob if the reference
  is longer.

- **More realistic skin — only reachable on the VRM / Blender side**: VRoid's FaceSkin/BodySkin
  layers expose no editable image via `vroid_list_layers`. After `vroid_export_vrm` → VRM import
  in Blender, the skin base-color images are `_04` (FaceSkin, 1024², sRGB) and `_10` (BodySkin,
  2048², alpha — keep it); the same image also feeds MToon `ShadeMultiplyTexture`. Edit the pixels
  (PIL/numpy) then `img.pixels.foreach_set(buf); img.update(); img.pack()` and re-save the
  `.blend`; `bpy.ops.export_scene.vrm(filepath=…)` writes a new VRM (17 materials / 27 images).
  Our "realistic" pass: multi-octave mottling ±2 %, micro-pores, stronger rose blush on cheeks and
  nose, soft highlights (forehead, nose bridge/tip, cheekbones, chin), gentle jaw/temple/nose-side
  shading, under-lip shadow and ~33 faint freckles from x 310–714, y 592–705 of the face texture.

## 5. Files and QA loop

- MCP file tools (`export_layer`, `import_layer`, `export_vrm`, `open`, `save`, `apply_custom file`)
  only accept paths in the allowed roots (`config/allowed_roots.json` or `VROID_ALLOWED_ROOTS`).
  Write working PNGs/renders to e.g. `~/Documents/VRoidMcp/<character>/`.
- Loop: one change → sample → `vroid_frame` (face / upper / body, front or threequarter) →
  `vroid_screenshot` → side-by-side sheet (PIL) → next. Check every garment piece against the
  reference: trim follows the lapels, cuffs and hem; pattern scale; ribbon colour; sock height.
- Save with `vroid_save` to our own copy (never overwrite a user file without asking); note what
  remains approximate.

## What we cannot do yet

- FaceSkin / BodySkin `vroid_list_layers` returns **no images** → skin texture painting (skincare
  detail, drawn blush, moles) is not exposed; only the skin colour parameters. Same for the
  eye-lid / iris raster layers (drew's `skin_texture` / `iris_texture` tools are not ported).
- No UV/PBR painting, no patterns not present in a VRoid texture; drawn pleats, crests and print
  details have no equivalent.
