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
