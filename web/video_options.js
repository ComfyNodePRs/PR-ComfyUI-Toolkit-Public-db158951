import { app } from "../../scripts/app.js";

app.registerExtension({
    name: "GrsAI.VideoModelOptions",
    beforeRegisterNodeDef(nodeType, data) {
        if (data.name !== "Grsai_VideoSession") return;
        const inputs = data.input.required;
        const options = inputs.model[1].grsai_video_options;

        function sync(node) {
            const selected = node.widgets?.find((widget) => widget.name === "model")?.value;
            const linked = node.inputs?.some((input) => input.name === "model" && input.link != null);
            const rules = !linked ? options[selected] : null;
            for (const name of ["resolution", "aspect_ratio"]) {
                const widget = node.widgets?.find((item) => item.name === name);
                if (!widget) continue;
                const values = rules?.[name] ?? inputs[name][0];
                widget.options.values = values;
                if (rules && !values.includes(widget.value)) widget.value = values[0];
            }
            const resolution = node.widgets?.find((widget) => widget.name === "resolution")?.value;
            const duration = node.widgets?.find((widget) => widget.name === "duration");
            if (duration) {
                const fixedResolution = !node.inputs?.some((input) => input.name === "resolution" && input.link != null);
                const bounds = fixedResolution ? rules?.duration?.[resolution] : null;
                duration.options.min = bounds?.[0] ?? inputs.duration[1].min;
                duration.options.max = bounds?.[1] ?? inputs.duration[1].max;
            }
            node.setDirtyCanvas?.(true, true);
        }

        const { onNodeCreated, onConfigure, onWidgetChanged, onConnectionsChange } = nodeType.prototype;
        nodeType.prototype.onNodeCreated = function () {
            const result = onNodeCreated?.apply(this, arguments);
            for (const widget of this.widgets?.filter((item) => ["model", "resolution"].includes(item.name)) ?? []) {
                const callback = widget.callback;
                widget.callback = (...args) => {
                    const result = callback?.apply(widget, args);
                    sync(this);
                    return result;
                };
            }
            sync(this);
            return result;
        };
        nodeType.prototype.onConfigure = function () {
            const result = onConfigure?.apply(this, arguments);
            sync(this);
            return result;
        };
        nodeType.prototype.onWidgetChanged = function (name) {
            const result = onWidgetChanged?.apply(this, arguments);
            if (name === "model" || name === "resolution") sync(this);
            return result;
        };
        nodeType.prototype.onConnectionsChange = function () {
            const result = onConnectionsChange?.apply(this, arguments);
            queueMicrotask(() => sync(this));
            return result;
        };
    },
});