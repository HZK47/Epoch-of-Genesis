# Hyperbox and Ars Nouveau embedded library

The exact unselected Hyperbox 6.0.0.1 and Ars Nouveau 5.14.0 candidates each embed an Infiniverse archive with SHA-256 ca0f8b3952120ec566d91d4aca79c9c9175309329c69b925507e9d627684bd5b. The Hyperbox jar-in-jar declaration identifies Infiniverse 2.0.1.0 in range [2.0.1.0,2.1.0.0). The embedded metadata identifies Infiniverse; the Ars parent contains other deeper nested archives not inspected in this comparison. Matching bytes do not establish loader selection, version compatibility or runtime behavior.

Run python tools/agent/hyperbox_infiniverse_probe.py --check. Hyperbox is an excluded, unselected candidate with provisional name-only identity; this comparison does not change that decision. Inspect all selected parent and nested dependencies and actual NeoForge jar-in-jar selection before drawing compatibility conclusions.
