# Observability Fix Candidates

### AC-1 · Silent exception swallow in stills() hides StoryForge failures from operators
Strength: Strong
Files: server/app.py
Snippet:
```
        with urllib.request.urlopen(STORYFORGE_URL + "/api/stories/enough/timeline?cast=goat", timeout=10) as r:
            tl = json.loads(r.read())
        out += [{"source": "StoryForge", "name": x["id"], "path": x["image"]} for x in tl.get("shots", [])]
    except Exception:
        pass
    if os.path.isdir(SCENEFORGE_EXPORTS):
        out += [{"source": "SceneForge", "name": f[:-4], "path": os.path.join(SCENEFORGE_EXPORTS, f)}
```

Problem:
The `except Exception: pass` in the `stills()` route catches every exception from the StoryForge fetch block and discards it with no log, no stderr write, no rethrow. This means a `KeyError` from a missing `"id"` or `"image"` key in a shot dict, a `json.JSONDecodeError` from a malformed response, a `urllib.error.URLError` from a downed StoryForge, or a `socket.timeout` all produce the identical observable outcome: the endpoint returns a 200 with only SceneForge stills and no server-side trace. An operator diagnosing "why are StoryForge stills missing?" has nothing to grep, no warning line, no stderr output, and no HTTP-level signal (no 206, no warning header). The overly broad `except Exception` also masks programming bugs (typos in dict keys, schema drift) that would otherwise surface as a loud traceback during development.

Solution:
Replace the bare `except Exception: pass` with `except Exception as exc:` followed by a single `logger.warning("StoryForge stills unavailable: %s", exc)` call, where `logger = logging.getLogger(__name__)` is defined at module scope (or imported at the top of the function alongside the existing `import json` / `import urllib.request`). The graceful-degradation contract is preserved: the `except` block does not rethrow, so execution falls through to the SceneForge branch and the endpoint still returns a 200 with whatever stills it can assemble. The only change is that the swallowed exception is now recorded at WARNING level with the exception class and message, giving an operator one greppable line that identifies both which source failed and why. No new dependency is introduced; `logging` is already the project's sanctioned Python logging primitive.

Benefits:
Once deployed, any StoryForge outage, timeout, schema change, or coding error in the fetch block produces a single WARNING line in the application log (e.g. `WARNING server.app - StoryForge stills unavailable: HTTP Error 503: Service Unavailable`), which an operator can grep, alert on, or correlate with StoryForge's own logs. Programming bugs such as a renamed key in the StoryForge API response surface immediately in development instead of silently returning an empty StoryForge list in production. The SceneForge fallback path is unchanged, so the endpoint's availability contract for clients is identical to before.

### AC-2 · Silent Error in Shot Creation Handler
Strength: Strong
Files: web/app.js
Snippet:
```
}
$('newShot').onclick = async () => {
  const t = prompt('Name for the new shot', 'New shot'); if (!t) return;
  try { const s = await api('/api/shots', {title: t}); await loadShots(s.id); } catch (e) { fail(e); }
};

// ---- editor ------------------------------------------------------------------------------------------
```

Problem:
The `catch (e)` block in `$('newShot').onclick` calls `fail(e)` without logging the error to console or rethrowing — and since the project has no metrics system, `fail(e)` may silently log or do nothing. Without console.error or rethrow, the error is not observable to developers or users, breaking UX (no feedback on failed shot creation) and making debugging impossible.

Solution:
Add `console.error('Failed to create new shot:', e)` inside the `catch (e)` block to ensure the error is visibly logged. Keep `fail(e)` if it’s intended to surface the error, but logging is mandatory for observability.

Benefits:
With this fix, errors during shot creation are immediately visible in the console, enabling debugging and user feedback — even without metrics or telemetry. The fix uses only available primitives (console.error) and does not fabricate non-existent systems.
