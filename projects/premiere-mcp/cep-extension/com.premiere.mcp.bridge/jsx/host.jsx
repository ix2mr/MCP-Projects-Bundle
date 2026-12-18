/* Adobe Premiere Pro ExtendScript (ES3) Host Library for Premiere MCP Bridge */

var PremiereMCP = (function () {
    // Minimal ES3 JSON serializer/parser fallback for older ExtendScript engines
    function jsonStringify(val) {
        if (typeof JSON !== "undefined" && JSON.stringify) {
            return JSON.stringify(val);
        }
        if (val === null || val === undefined) return "null";
        var t = typeof val;
        if (t === "number" || t === "boolean") return String(val);
        if (t === "string") {
            return '"' + val
                .replace(/\\/g, "\\\\")
                .replace(/"/g, '\\"')
                .replace(/\r/g, "\\r")
                .replace(/\n/g, "\\n")
                .replace(/\t/g, "\\t") + '"';
        }
        if (val instanceof Array) {
            var arr = [];
            for (var i = 0; i < val.length; i++) {
                arr.push(jsonStringify(val[i]));
            }
            return "[" + arr.join(",") + "]";
        }
        if (t === "object") {
            var parts = [];
            for (var k in val) {
                if (val.hasOwnProperty(k) && typeof val[k] !== "function" && val[k] !== undefined) {
                    parts.push(jsonStringify(String(k)) + ":" + jsonStringify(val[k]));
                }
            }
            return "{" + parts.join(",") + "}";
        }
        return "null";
    }

    function jsonParse(str) {
        if (!str) return {};
        if (typeof JSON !== "undefined" && JSON.parse) {
            return JSON.parse(str);
        }
        return eval("(" + str + ")");
    }

    function collectProjectItems(bin, depth) {
        var items = [];
        if (!bin || !bin.children) return items;
        var maxDepth = depth || 0;
        for (var i = 0; i < bin.children.numItems; i++) {
            var item = bin.children[i];
            var entry = {
                name: item.name,
                nodeId: item.nodeId,
                type: item.type,
                mediaPath: ""
            };
            try { entry.mediaPath = item.getMediaPath(); } catch (e) {}
            if (item.type === 2 && maxDepth < 4) { // BIN
                entry.children = collectProjectItems(item, maxDepth + 1);
            }
            items.push(entry);
        }
        return items;
    }

    function findProjectItemByNameOrId(bin, query) {
        if (!bin || !bin.children) return null;
        for (var i = 0; i < bin.children.numItems; i++) {
            var item = bin.children[i];
            if (item.nodeId === query || item.name === query) {
                return item;
            }
            if (item.type === 2) {
                var found = findProjectItemByNameOrId(item, query);
                if (found) return found;
            }
        }
        return null;
    }

    function findSequence(nameOrId) {
        if (!app.project) return null;
        if (!nameOrId) return app.project.activeSequence;
        for (var i = 0; i < app.project.sequences.numSequences; i++) {
            var seq = app.project.sequences[i];
            if (seq.name === nameOrId || seq.sequenceID === nameOrId) {
                return seq;
            }
        }
        return null;
    }

    var handlers = {
        ping: function () {
            return {
                appName: app.appName || "Adobe Premiere Pro",
                version: app.version || "unknown",
                build: app.build || "unknown",
                hasProject: Boolean(app.project && app.project.name)
            };
        },

        get_project_info: function () {
            if (!app.project) throw new Error("No open project in Premiere Pro.");
            var seqs = [];
            for (var i = 0; i < app.project.sequences.numSequences; i++) {
                var s = app.project.sequences[i];
                seqs.push({
                    name: s.name,
                    sequenceID: s.sequenceID,
                    isActive: Boolean(app.project.activeSequence && app.project.activeSequence.sequenceID === s.sequenceID)
                });
            }
            return {
                name: app.project.name,
                path: app.project.path,
                activeSequence: app.project.activeSequence ? app.project.activeSequence.name : null,
                sequenceCount: seqs.length,
                sequences: seqs,
                items: collectProjectItems(app.project.rootItem, 0)
            };
        },

        open_project: function (p) {
            if (!p.project_path) throw new Error("project_path is required.");
            var ok = app.openDocument(p.project_path);
            return { opened: Boolean(ok), project_path: p.project_path };
        },

        save_project: function () {
            if (!app.project) throw new Error("No open project.");
            app.project.save();
            return { saved: true, path: app.project.path };
        },

        import_media: function (p) {
            if (!app.project) throw new Error("No open project.");
            if (!p.file_paths || !p.file_paths.length) throw new Error("file_paths list is required.");
            var targetBin = app.project.rootItem;
            if (p.bin_name) {
                var existing = findProjectItemByNameOrId(app.project.rootItem, p.bin_name);
                if (existing && existing.type === 2) {
                    targetBin = existing;
                } else {
                    targetBin = app.project.rootItem.createBin(p.bin_name);
                }
            }
            var ok = app.project.importFiles(p.file_paths, true, targetBin, false);
            return { imported: Boolean(ok), count: p.file_paths.length, bin: targetBin.name };
        },

        list_sequences: function () {
            if (!app.project) throw new Error("No open project.");
            var seqs = [];
            for (var i = 0; i < app.project.sequences.numSequences; i++) {
                var s = app.project.sequences[i];
                seqs.push({
                    name: s.name,
                    sequenceID: s.sequenceID,
                    videoTracks: s.videoTracks.numTracks,
                    audioTracks: s.audioTracks.numTracks,
                    isActive: Boolean(app.project.activeSequence && app.project.activeSequence.sequenceID === s.sequenceID)
                });
            }
            return { count: seqs.length, sequences: seqs };
        },

        create_sequence: function (p) {
            if (!app.project) throw new Error("No open project.");
            var name = p.name || "New Sequence";
            var seq = app.project.createNewSequence(name, "seq_" + (new Date().getTime()));
            if (!seq) throw new Error("Failed to create sequence (ensure a sequence preset or clip exists).");
            return { name: seq.name, sequenceID: seq.sequenceID };
        },

        set_active_sequence: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("Sequence not found: " + p.sequence_name);
            app.project.activeSequence = seq;
            return { activeSequence: seq.name, sequenceID: seq.sequenceID };
        },

        get_timeline_info: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("No active or matching sequence found.");

            function dumpTracks(trackCollection) {
                var out = [];
                for (var t = 0; t < trackCollection.numTracks; t++) {
                    var tr = trackCollection[t];
                    var clips = [];
                    for (var c = 0; c < tr.clips.numItems; c++) {
                        var cl = tr.clips[c];
                        clips.push({
                            name: cl.name,
                            startSeconds: cl.start ? cl.start.seconds : 0,
                            endSeconds: cl.end ? cl.end.seconds : 0,
                            durationSeconds: cl.duration ? cl.duration.seconds : 0,
                            inPointSeconds: cl.inPoint ? cl.inPoint.seconds : 0,
                            outPointSeconds: cl.outPoint ? cl.outPoint.seconds : 0,
                            mediaType: cl.mediaType || ""
                        });
                    }
                    out.push({
                        index: t,
                        name: tr.name,
                        muted: Boolean(tr.isMuted && tr.isMuted()),
                        clipCount: clips.length,
                        clips: clips
                    });
                }
                return out;
            }

            var playhead = 0;
            try { playhead = seq.getPlayerPosition().seconds; } catch (e) {}

            return {
                name: seq.name,
                sequenceID: seq.sequenceID,
                playheadSeconds: playhead,
                videoTracks: dumpTracks(seq.videoTracks),
                audioTracks: dumpTracks(seq.audioTracks)
            };
        },

        add_clip_to_timeline: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("No active or matching sequence found.");
            var item = findProjectItemByNameOrId(app.project.rootItem, p.clip_name_or_id);
            if (!item) throw new Error("Project item not found: " + p.clip_name_or_id);

            var trackIndex = p.track_index || 0;
            var timeSeconds = p.time_seconds || 0;
            var trackType = (p.track_type || "video").toLowerCase();
            var mode = (p.mode || "overwrite").toLowerCase();

            var tracks = trackType === "audio" ? seq.audioTracks : seq.videoTracks;
            if (trackIndex < 0 || trackIndex >= tracks.numTracks) {
                throw new Error("Invalid track_index " + trackIndex + " (available: 0.." + (tracks.numTracks - 1) + ")");
            }
            var track = tracks[trackIndex];
            if (mode === "insert") {
                track.insertClip(item, timeSeconds);
            } else {
                track.overwriteClip(item, timeSeconds);
            }
            return {
                added: true,
                sequence: seq.name,
                clip: item.name,
                trackType: trackType,
                trackIndex: trackIndex,
                timeSeconds: timeSeconds,
                mode: mode
            };
        },

        add_marker: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("No active or matching sequence found.");
            var t = p.time_seconds || 0;
            var marker = seq.markers.createMarker(t);
            if (p.name) marker.name = p.name;
            if (p.comment) marker.comments = p.comment;
            if (p.duration_seconds && p.duration_seconds > 0) {
                marker.end = t + p.duration_seconds;
            }
            if (typeof p.color_index === "number" && marker.setColorByIndex) {
                marker.setColorByIndex(p.color_index);
            }
            return {
                added: true,
                sequence: seq.name,
                timeSeconds: t,
                name: marker.name,
                comments: marker.comments
            };
        },

        set_playhead: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("No active or matching sequence found.");
            var secs = Number(p.time_seconds || 0);
            var ticks = Math.round(secs * 254016000000);
            seq.setPlayerPosition(String(ticks));
            return { sequence: seq.name, playheadSeconds: secs };
        },

        export_sequence: function (p) {
            var seq = findSequence(p.sequence_name);
            if (!seq) throw new Error("No active or matching sequence found.");
            if (!p.output_path) throw new Error("output_path is required.");
            if (!p.preset_path) throw new Error("preset_path (.epr) is required.");

            var workArea = typeof p.work_area_type === "number" ? p.work_area_type : 0; // 0 = Entire, 1 = In-to-Out, 2 = Work Area
            if (p.use_media_encoder) {
                app.encoder.launchEncoder();
                var jobId = app.encoder.encodeSequence(seq, p.output_path, p.preset_path, workArea, 1);
                app.encoder.startBatch();
                return { queued: true, jobId: jobId, output_path: p.output_path };
            } else {
                var res = seq.exportAsMediaDirect(p.output_path, p.preset_path, workArea);
                return { exported: res === "No Error" || res === true || res === 0, rawResult: String(res), output_path: p.output_path };
            }
        },

        execute_extendscript: function (p) {
            if (!p.code) throw new Error("code is required.");
            var fn = new Function("app", p.code);
            var out = fn(app);
            return { result: out === undefined ? null : out };
        }
    };

    return {
        dispatch: function (action, payloadJson) {
            try {
                var payload = jsonParse(payloadJson);
                var fn = handlers[action];
                if (!fn) {
                    return jsonStringify({ success: false, error: "Unknown action: " + action });
                }
                var data = fn(payload);
                return jsonStringify({ success: true, data: data });
            } catch (err) {
                return jsonStringify({
                    success: false,
                    error: err && err.message ? String(err.message) : String(err)
                });
            }
        }
    };
})();
