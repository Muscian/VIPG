#include "VisionDeck.fxh"
VD_PARAM(RectA,5); VD_PARAM(EffectA,6);
VD_PARAM(RectB,7); VD_PARAM(EffectB,8);
VD_PARAM(RectC,9); VD_PARAM(EffectC,10);
float4 Zones(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    float4 c=tex2D(VDSampler,uv);
    if (VDMaster.x<0.5) return c;
    // The first matching region wins when regions overlap.
    float4 effect;
    if (VDLayout.x>=1 && inside(uv,RectA)) effect=EffectA;
    else if (VDLayout.x>=2 && inside(uv,RectB)) effect=EffectB;
    else if (VDLayout.x>=3 && inside(uv,RectC)) effect=EffectC;
    else return float4(c.rgb*(1.0-VDDetail.w),c.a);
    return float4(adjust(c.rgb,effect.x,effect.y,effect.z),c.a);
}
technique DynamicZones { pass { VertexShader=VDVertex; PixelShader=Zones; } }
