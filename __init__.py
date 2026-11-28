from .creative_prompt_enhancer import (
    CreativePromptEnhancer,
    register_api_routes,
)

register_api_routes()

WEB_DIRECTORY = "./web"

NODE_CLASS_MAPPINGS = {
    "CreativePromptEnhancer": CreativePromptEnhancer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CreativePromptEnhancer": "✨ Creative Prompt Enhancer",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
