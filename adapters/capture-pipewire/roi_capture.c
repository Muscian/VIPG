/* VisionDeck, MIT. Receive PipeWire buffers through GStreamer and copy only ROI. */
#include <gst/app/gstappsink.h>
#include <gst/video/video.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct { GstElement *pipeline; GstAppSink *sink; } Stream;

Stream *vd_open(unsigned node) {
    gst_init(NULL, NULL);
    char *desc = g_strdup_printf("pipewiresrc path=%u ! video/x-raw,format={BGRx,BGRA,RGBx,RGBA} ! appsink name=frames max-buffers=1 drop=true sync=false", node);
    GError *err = NULL;
    GstElement *pipeline = gst_parse_launch(desc, &err);
    g_free(desc);
    if (err || !pipeline) {
        if (pipeline) gst_object_unref(pipeline);
        g_clear_error(&err);
        return NULL;
    }
    if (gst_element_set_state(pipeline, GST_STATE_PLAYING) == GST_STATE_CHANGE_FAILURE) {
        gst_element_set_state(pipeline, GST_STATE_NULL);
        gst_object_unref(pipeline);
        return NULL;
    }
    Stream *stream = g_new0(Stream, 1);
    stream->pipeline = pipeline;
    stream->sink = GST_APP_SINK(gst_bin_get_by_name(GST_BIN(pipeline), "frames"));
    return stream;
}

unsigned char *vd_frame(Stream *s, double x, double y, double width, double height, int *w, int *h) {
    GstSample *sample = gst_app_sink_try_pull_sample(s->sink, 2 * GST_SECOND);
    if (!sample) return NULL;
    GstVideoInfo info;
    GstVideoFrame frame;
    unsigned char *out = NULL;
    if (gst_video_info_from_caps(&info, gst_sample_get_caps(sample)) &&
        gst_video_frame_map(&frame, &info, gst_sample_get_buffer(sample), GST_MAP_READ)) {
        int left = CLAMP((int)(x * info.width), 0, info.width - 1);
        int top = CLAMP((int)(y * info.height), 0, info.height - 1);
        *w = CLAMP((int)lround((x + width) * info.width) - left, 1, info.width - left);
        *h = CLAMP((int)lround((y + height) * info.height) - top, 1, info.height - top);
        out = g_try_malloc_n((size_t)*w * *h, 3);
        const unsigned char *base = GST_VIDEO_FRAME_PLANE_DATA(&frame, 0);
        int stride = GST_VIDEO_FRAME_PLANE_STRIDE(&frame, 0);
        int red = GST_VIDEO_INFO_COMP_POFFSET(&info, 0);
        int blue = GST_VIDEO_INFO_COMP_POFFSET(&info, 2);
        if (out) for (int row = 0; row < *h; ++row) {
            const unsigned char *src = base + (ptrdiff_t)(top + row) * stride + left * 4;
            unsigned char *dst = out + (size_t)row * *w * 3;
            for (int col = 0; col < *w; ++col, src += 4, dst += 3) {
                dst[0] = src[red]; dst[1] = src[1]; dst[2] = src[blue];
            }
        }
        gst_video_frame_unmap(&frame);
    }
    gst_sample_unref(sample);
    return out;
}
void vd_free(void *data) { g_free(data); }
void vd_close(Stream *s) {
    gst_element_set_state(s->pipeline, GST_STATE_NULL);
    gst_object_unref(s->sink);
    gst_object_unref(s->pipeline);
    g_free(s);
}
