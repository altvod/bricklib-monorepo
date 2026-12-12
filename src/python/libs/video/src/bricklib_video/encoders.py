"""Select an encoder at the export boundary."""

from bricklib_video.encoding import ImageSequenceVideoEncoder, VideoEncoder
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.ffmpeg import FfmpegVideoEncoder


def default_video_encoder_for_profile(
    export_profile: VideoExportProfile,
) -> VideoEncoder:
    """
    Return the default concrete encoder for a video export profile.
    """
    if (
        export_profile.container.strip().lower() == "image-sequence"
        or export_profile.codec.strip().lower() == "manifest"
    ):
        return ImageSequenceVideoEncoder()

    return FfmpegVideoEncoder()
