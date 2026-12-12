from pathlib import Path

from fschema import FSLoader

from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.asset_library.schema import AssetLibraryFSchema


class AssetLibraryLoader:
    """
    Loads reusable asset library directories.
    """

    def load_library(self, library_path: str | Path) -> AssetLibrary:
        """
        Load one asset library directory.
        """
        return FSLoader(AssetLibraryFSchema()).load(str(library_path))
