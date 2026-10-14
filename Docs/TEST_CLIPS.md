TEST CLIPS (2026-10-13) -- 3 stills from BD-01, 3 seconds each, same prompt and seed per still.

Wan 2.1 Fun-InP 1.3B (832x480, 16 fps, ~150 s per clip warm):
- Keeps the painted backdrop and palette very well.
- Loses the characters when anything big happens: the torch goat spins and its arm melts; the whip shot
  collapses into a dust cloud; the doorway goat shrinks and slumps. Fine for scenery drift, not for acting.

Wan 2.2 TI2V 5B (960x544, 24 fps, ~10 min per clip on this shared GPU):
- Torch: identity holds (face, horns, clothes), flame flickers and curls, gentle head motion. A clear step up.
- Whip: the first second is right (pig raises whip, goat holds), then the camera lurches and the goat swings into a huge
  foreground blur. Two-character action is where it still breaks.
- Doorway: rock-steady, identity and backdrop perfect, but almost no motion (a head tilt). Safe for ambient shots.

Read so far: 5B is the one to build on. Quiet single-character shots work now; big action and two-character contact need
shorter clips, a stronger motion prompt, or layered/puppet animation (SceneForge sprites). Next: try 2 s clips, other seeds,
motion-strength wording, and first+last-frame clips for the action beats.

Wan 2.2 I2V 14B, two experts, fp8 (832x480, 16 fps, 20 steps, whip only) -- 14 min for 3 s, GPU session held, RAM stayed > 2 GB:
- Whip: the best identity so far. Pig and goat keep their species, faces and clothes for the whole clip; the 5B version turned
  the goat's face into a pig muzzle by the end. Motion between the two characters is physically coherent (pig lunges and
  swings, goat recoils).
- Still wrong: it does not do the beat we asked for (pig bends and lashes low instead of cracking overhead), the camera drifts so
  the goat leaves frame, and the prompt's "dust kicks up" takes over the last third. Next: "static locked-off camera", drop the dust
  wording, more explicit staging, other seeds. Cost is ~1.4x the 5B run, not the 3-4x I feared.
