# GregLink recipe-schema transformation

The [creator project](https://www.curseforge.com/minecraft/mc-mods/greglink) reports testing GTCEu 7.0.1/7.0.2 with KubeJS 2101.7.x and says the GT shaped recipe schema is disabled. Current unselected local candidates are GTCEu 7.0.2 and KubeJS 2101.7.2-build.381; the creator's general version statement does not prove this exact combination was tested.

The exact unselected GregLink 0.1.0 candidate SHA-256 d6f9c15722d363c7314de5242ef84a9f24910c7a0eb87a1a463ed8a9848c60c8 routes the GTShapedRecipeSchema class to a helper which constructs bytecode replacing its static initializer with a new RecipeSchema built from an empty RecipeKey array assigned to SCHEMA. The unselected GTCEu 7.0.2 candidate SHA-256 c09a550523e931342a575193cbaad2e4b643e5de2cefe280cd1de540022c6388 declares that class, SCHEMA and a static initializer. This is a static transformation anchor, not evidence the transformation ran or that recipes function.

Repeat the bounded rights-checked check with python tools/agent/greglink_schema_probe.py --check. For the selected versions, inspect load ordering and transformer conflicts; test custom shaped recipes, scripts, materials and machine recipes under the user's runtime constraints. The original list has no provider URL, so matching-name project identity remains provisional. No game or mod code was executed.
