# Cricsheet data and derived model

The simulation uses a compact set of phase and batter-style probabilities derived from Cricsheet's Indian Premier League JSON archive. The raw archive is intentionally not committed; `scripts/calibrate_model.py --download` retrieves it from the source URL.

Cricsheet match data is available under the [Open Data Commons Attribution License (ODC-By) 1.0](https://cricsheet.org/licensing/). This repository attributes Cricsheet as the source, records the license in the generated model metadata, and includes the license text in this directory. The generated probability model is a derived data product; preserve the attribution and license notice if redistributing it.

The application code has no repository-level license declaration. The Cricsheet data license applies to the source database and its derived data, not to the original application code.
