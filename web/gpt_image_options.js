import { app } from "../../scripts/app.js";

const nodeNames = new Set(["Grsai_GPTImage", "Grsai_GPTImageSession"]);
const hiddenState = Symbol("GrsAI hidden setting");
const modelState = new WeakMap();
const migrationKey = "grsai_matched_options";
const ratio = (label) => /\((\d+:\d+)(?:,|\))/.exec(label)?.[1];

function widgetByName(node, name) {
    return node.widgets?.find((item) => item.name === name);
}

function linked(node, name) {
    return node.inputs?.some((input) => input.name === name && input.link != null);
}

function setHidden(widget, hidden) {
    if (!widget) return false;
    if (hidden && !widget[hiddenState]) {
        widget[hiddenState] = {
            type: widget.type, hidden: widget.hidden,
            optionHidden: widget.options.hidden, computeSize: widget.computeSize,
        };
        widget.type = "hidden";
        widget.hidden = true;
        widget.options.hidden = true;
        widget.computeSize = () => [0, -4];
        return true;
    }
    if (!hidden && widget[hiddenState]) {
        const old = widget[hiddenState];
        widget.type = old.type;
        widget.hidden = old.hidden;
        widget.options.hidden = old.optionHidden;
        widget.computeSize = old.computeSize;
        delete widget[hiddenState];
        return true;
    }
    return false;
}

function setChoices(node, name, choices, managed) {
    const widget = widgetByName(node, name);
    if (!widget) return false;
    const connected = linked(node, name);
    let changed = setHidden(widget, managed && !connected && choices.length === 1);
    if (connected) return changed;
    const current = widget.options.values;
    if (!Array.isArray(current) || choices.length !== current.length || choices.some((value, i) => value !== current[i])) {
        widget.options.values = [...choices];
        changed = true;
    }
    if (managed && !choices.includes(widget.value)) {
        widget.value = choices[0];
        changed = true;
    }
    return changed;
}

function copyRatio(node, fromName, toName) {
    if (linked(node, fromName) || linked(node, toName)) return false;
    const from = widgetByName(node, fromName);
    const to = widgetByName(node, toName);
    if (!from || !to || to.value !== "auto") return false;
    const orientation = ratio(from.value);
    if (!orientation) return false;
    const matches = to.options.values.filter((option) => ratio(option) === orientation);
    const equivalent = matches.find((option) => option.endsWith(", 1K)")) ?? matches[0];
    if (!equivalent) return false;
    to.value = equivalent;
    return true;
}

app.registerExtension({
    name: "GrsAI.GPTImageModelOptions",
    beforeRegisterNodeDef(nodeType, data) {
        if (!nodeNames.has(data.name)) return;
        const rules = data.input.required.model[1].grsai_model_options;
        if (!rules) return;
        const all = Object.fromEntries(
            ["quality", "background"].map((name) => [name, data.input.optional[name][0]])
        );

        function sync(node, loading = false) {
            const model = widgetByName(node, "model")?.value;
            const config = !linked(node, "model") ? rules[model] : null;
            const previous = loading ? null : modelState.get(node);
            modelState.set(node, config);
            const size = config?.size;
            const inactive = size === "aspect_ratio_hd" ? "aspect_ratio" : "aspect_ratio_hd";
            node.properties ??= {};
            const legacy = loading && !node.properties[migrationKey];
            let changed = false;

            // Old graphs could save 9:16 in the inactive field while the active one stayed on auto.
            if (size && (legacy || previous?.size === inactive)) {
                changed = copyRatio(node, inactive, size);
            }
            if (loading || previous) node.properties[migrationKey] = true;

            for (const name of ["aspect_ratio", "aspect_ratio_hd"]) {
                const widget = widgetByName(node, name);
                if (widget && size === name) widget.label = name === "aspect_ratio_hd" ? "输出尺寸（1K–4K）" : "输出宽高比（1K）";
                changed = setHidden(widget, Boolean(size && name !== size && !linked(node, name))) || changed;
            }
            for (const name of ["quality", "background"]) {
                changed = setChoices(node, name, config?.[name] ?? all[name], Boolean(config)) || changed;
            }
            if (changed) {
                node.graph?.trigger?.("node:slot-label:changed", { nodeId: node.id, slotType: 2 });
                node.setDirtyCanvas?.(true, true);
            }
        }

        const { onNodeCreated, onConfigure, onWidgetChanged, onConnectionsChange } = nodeType.prototype;
        nodeType.prototype.onNodeCreated = function () {
            const result = onNodeCreated?.apply(this, arguments);
            const model = widgetByName(this, "model");
            if (model) {
                const callback = model.callback;
                model.callback = (...args) => {
                    const result = callback?.apply(model, args);
                    sync(this);
                    return result;
                };
            }
            sync(this);
            return result;
        };
        nodeType.prototype.onConfigure = function () {
            const result = onConfigure?.apply(this, arguments);
            sync(this, true);
            return result;
        };
        nodeType.prototype.onWidgetChanged = function (name) {
            const result = onWidgetChanged?.apply(this, arguments);
            if (name === "model") sync(this);
            return result;
        };
        nodeType.prototype.onConnectionsChange = function () {
            const result = onConnectionsChange?.apply(this, arguments);
            queueMicrotask(() => sync(this));
            return result;
        };
    },
});