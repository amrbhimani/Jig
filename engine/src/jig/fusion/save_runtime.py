# ruff: noqa
"""Runs inside Autodesk Fusion: pasted into the scripts that save a document and report its version.

Document.save and saveAs return when the upload has started: "processing continues on the cloud",
and DataFile.isComplete turns true when "all information related to the DataFile is now available"
(Fusion's API help). Read straight after the save, the version is still the one before it."""
import adsk.core, time

SAVE_WAIT_S = 10.0  # the longest wait for Fusion to give the new version
SCRIPT_LIMIT_S = 50.0  # and never past this much of the script: the MCP call times out at about 60 s


def version_before_save(doc):
    """The document's latest version now; 0 for one never saved."""
    df = doc.dataFile
    return df.latestVersionNumber if df is not None else 0


def version_after_save(doc, before, started, wait_s=SAVE_WAIT_S):
    """{'version', 'version_before_save'} after a save that made a new version. The number is given
    only once Fusion shows a later version than `before` and has finished processing the file; if it
    does not within the wait, 'version' is None and 'version_note' says it is unknown. The document
    is saved by now, so nothing here raises. started: time.time() at the start of the script."""
    end = min(time.time() + wait_s, started + SCRIPT_LIMIT_S)
    why = 'Fusion had not finished the save'
    while True:
        try:
            df = doc.dataFile
            now = df.latestVersionNumber if df is not None else 0
            if now > before and df.isComplete:
                return {'version': now, 'version_before_save': before}
        except Exception as e:
            why = 'Fusion could not give it: %s' % e
        if time.time() >= end:
            return {'version': None, 'version_before_save': before, 'version_note': 'version after save: unknown (%s)' % why}
        adsk.doEvents()  # the upload is handled by Fusion's own event loop
        time.sleep(0.1)
