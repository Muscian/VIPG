// Gamescope looks up runtime uniforms by their source annotation.
#define VD_COMPOSITOR
#define VD_PARAM(name, index) uniform float4 name < source = #name; slot = index; >
#include "VisionDeck.fxh"
#include "VisionDeck_SmartContrastAndEdges.fx"

// Keep each pass's input texture equivalent to the input used by vkBasalt.
texture VDGlobalFrame { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA8; };
texture VDRegionalFrame { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA8; };
sampler VDGlobalSampler { Texture = VDGlobalFrame; AddressU = CLAMP; AddressV = CLAMP; };
sampler VDRegionalSampler { Texture = VDRegionalFrame; AddressU = CLAMP; AddressV = CLAMP; };

#define VDSampler VDGlobalSampler
#include "VisionDeck_DynamicZones.fx"
#undef VDSampler

#define VDSampler VDRegionalSampler
#include "VisionDeck_MagnifierPiP.fx"
#undef VDSampler

technique VisionDeck {
    pass GlobalSettings { VertexShader=VDVertex; PixelShader=Smart; RenderTarget=VDGlobalFrame; }
    pass RegionalFilters { VertexShader=VDVertex; PixelShader=Zones; RenderTarget=VDRegionalFrame; }
    pass GameView { VertexShader=VDVertex; PixelShader=Magnify; }
}
