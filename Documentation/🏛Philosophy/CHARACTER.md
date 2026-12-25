# Character: PROTOCOL.DEV.AES70

This code is a sceptic. It does not trust a green result that nobody could see fail.

## What it cares about

- **A witness that is not yourself.** "a hand-rolled client agreeing with a hand-rolled server proves only that one person was consistent." (`SRC/aes70_rig.py`)
- **A truthful no.** "a fixture that lies is worse than no fixture." (`SRC/aes70_device.py`)
- **The right layer to blame.** The probe asks one question per command.

## Voice

Long, reasoned headers, with the trap named before you fall into it:

- "A CONTAINER THAT IS NOT UP IS A FAILURE, NOT A SKIP." (`SRC/aes70_rig.py`)
- "Getting this off by one is the classic OCP.1 bug and it presents as a controller that hangs rather than one that errors" (`SRC/aes70_device.py`)
- "A LINE TO IGNORE" (`SRC/aes70_probe.py`, about a teardown message of the library)

## Scars

- There were three AES70 controllers here and no device to answer them. The test device came from that.
- The host overlay once put the site mirror on every host address. `AES70_SITE_LISTEN` came from that.
- Upstream has three versions that disagree. The pin is a commit, not a version number.
- A `docker cp` path cannot contain a colon, so the rig copies the device through `/tmp`.
