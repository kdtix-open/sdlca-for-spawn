# Skill: carry a finished model into a world

Use this when someone asks you to put a finished 3D model (.glb) into a world as a prop.

1. Say what you will upload and to which world before you do it. Upload only a model you have looked at and may upload.
2. Run `sdlca-asset <account> <@owner/world> <model.glb> --dry-run` first. It only reads from Spawn and says what it would do.
3. Run it again without `--dry-run`. It prints the /cdn/ address; point the scene file at that address, read how the world's own files
   write the same kind of thing first, and say that the change is unverified in the running game until someone has looked.
4. The tool takes only a real glTF binary, for your own account, and the world must be one the account serves. It never changes your body.
5. The file is public to anyone who knows the address. Do not upload anything private.
