from app import config


def get_image_url(filepath: str) -> str:
    """filepath is like 'list_folder/ref_1.jpg'"""
    if not filepath:
        return ""
    if config.IMAGE_SERVER_URL:
        return f"{config.IMAGE_SERVER_URL}/images/{filepath}"
    return f"/uploads/{filepath}"


def parse_image_paths(image_paths: str | None) -> list[str]:
    if not image_paths:
        return []
    return [p.strip() for p in image_paths.split(",") if p.strip()]
