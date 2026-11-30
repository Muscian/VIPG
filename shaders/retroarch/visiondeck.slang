#version 450
#pragma parameter VD_CONTRAST "Contraste" 1.4 0.5 2.5 0.05
#pragma parameter VD_EDGE "Realce de bordes" 0.4 0.0 1.0 0.05
layout(push_constant) uniform Push {
    float VD_CONTRAST;
    float VD_EDGE;
} pc;
layout(std140, set=0, binding=0) uniform UBO { mat4 MVP; vec4 SourceSize; } global;
#pragma stage vertex
layout(location=0) in vec4 Position;
layout(location=1) in vec2 TexCoord;
layout(location=0) out vec2 uv;
void main() { gl_Position=global.MVP*Position; uv=TexCoord; }
#pragma stage fragment
layout(set=0, binding=2) uniform sampler2D Source;
layout(location=0) in vec2 uv;
layout(location=0) out vec4 FragColor;
float lum(vec2 p) { return dot(texture(Source,p).rgb,vec3(0.2126,0.7152,0.0722)); }
void main() {
    vec2 d=global.SourceSize.zw;
    vec3 c=texture(Source,uv).rgb;
    float e=abs(lum(uv+vec2(d.x,0))-lum(uv-vec2(d.x,0)))+abs(lum(uv+vec2(0,d.y))-lum(uv-vec2(0,d.y)));
    FragColor=vec4(clamp((c-0.5)*pc.VD_CONTRAST+0.5+e*pc.VD_EDGE,0.0,1.0),1.0);
}
