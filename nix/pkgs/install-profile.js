/* global ChromeUtils, Components, Services */

function installTextfoxProfile(storePath) {
  const { classes: Cc, interfaces: Ci, results: Cr } = Components;
  const names = ["userChrome.css", "userContent.css"];
  const header = /^\/\* Textfox Nix SHA-256: ([a-f0-9]{64}) \*\/\n$/;
  const headerLength = "/* Textfox Nix SHA-256: ".length + 64 + " */\n".length;

  function fileType(file, isExpectedType) {
    try {
      return !file.isSymlink() && isExpectedType(file) ? "expected" : "conflict";
    } catch (error) {
      if (error.result === Cr.NS_ERROR_FILE_NOT_FOUND) return "missing";
      throw error;
    }
  }

  function read(file, consume) {
    const input = Cc["@mozilla.org/network/file-input-stream;1"].createInstance(Ci.nsIFileInputStream);
    input.init(file, -1, -1, 0);
    try {
      const binary = Cc["@mozilla.org/binaryinputstream;1"].createInstance(Ci.nsIBinaryInputStream);
      binary.setInputStream(input);
      return consume(input, binary);
    } finally {
      input.close();
    }
  }

  function managedDigest(file) {
    return read(file, (input, binary) => {
      if (input.available() < headerLength) return null;
      const match = header.exec(binary.readBytes(headerLength));
      if (!match) return null;
      const hash = Cc["@mozilla.org/security/hash;1"].createInstance(Ci.nsICryptoHash);
      hash.initWithString("sha256");
      hash.updateFromStream(input, 0xffffffff);
      const digest = Array.from(hash.finish(false), (byte) =>
        byte.charCodeAt(0).toString(16).padStart(2, "0")
      ).join("");
      return digest === match[1] ? digest : null;
    });
  }

  function stage(output, bytes) {
    const binary = Cc["@mozilla.org/binaryoutputstream;1"].createInstance(Ci.nsIBinaryOutputStream);
    binary.setOutputStream(output);
    binary.writeByteArray(bytes);
  }

  function publish(output, stillOwned) {
    if (!stillOwned()) throw new Error("Profile stylesheet changed during write");
    output.QueryInterface(Ci.nsISafeOutputStream).finish();
  }

  function warn(message) {
    Services.console.logStringMessage("Textfox Nix: " + message);
  }

  try {
    const { FileUtils } = ChromeUtils.importESModule("resource://gre/modules/FileUtils.sys.mjs");
    const chrome = Services.dirsvc.get("ProfD", Ci.nsIFile);
    chrome.append("chrome");
    const directoryType = fileType(chrome, (file) => file.isDirectory());
    if (directoryType === "conflict") {
      warn("The profile chrome path is a symbolic link or is not a directory. Skipping installation.");
      return;
    }

    // Reserve an empty destination exclusively, then stream the CSS into a
    // sibling temporary file. Only a marked, still-empty reservation can resume.
    function reserved(file, marker) {
      return fileType(marker, item => item.isDirectory()) === "expected" &&
        fileType(file, item => item.isFile()) === "expected" && file.fileSize === 0;
    }

    // A crash after finish() can leave a pending marker next to published
    // CSS. Retire it even on a no-op or conflict, before a later user edit
    // can turn that file into what looks like an empty reservation.
    const destinations = names.map(name => {
      const destination = chrome.clone();
      destination.append(name);
      const marker = chrome.clone();
      marker.append(".textfox-nix-" + name + ".pending");
      const markerType = fileType(marker, file => file.isDirectory());
      if (markerType === "conflict") throw new Error("Invalid reservation for " + name);
      const type = fileType(destination, file => file.isFile());
      if (markerType === "expected" && type === "expected" && destination.fileSize > 0) {
        marker.remove(false);
      }
      return { name, destination, type, marker, markerType };
    });

    // Verify both destinations before writing either stylesheet.
    const updates = [];
    for (const { name, destination, type, marker, markerType } of destinations) {
      const previous = type === "expected" ? managedDigest(destination) : null;
      if (type !== "missing" && previous === null && !reserved(destination, marker)) {
        warn("Keeping " + name + ". Back it up and move it aside to let Textfox manage that path.");
        return;
      }

      const source = new FileUtils.File(storePath);
      source.append(name);
      const next = managedDigest(source);
      if (!next) throw new Error("Invalid Nix package stylesheet " + name);
      if (previous !== next) {
        const bytes = read(source, (input, binary) =>
          binary.readByteArray(input.available())
        );
        updates.push({ destination, previous, next, bytes, marker, markerType, type });
      }
    }

    const transaction = chrome.clone();
    transaction.append(".textfox-nix-pair.pending");
    const pairType = fileType(transaction, file => file.isDirectory());
    if (pairType === "conflict") throw new Error("Invalid stylesheet transaction marker");
    if (!updates.length) {
      if (pairType === "expected") transaction.remove(false);
      return;
    }
    if (directoryType === "missing") {
      chrome.create(Ci.nsIFile.DIRECTORY_TYPE, FileUtils.PERMS_DIRECTORY);
    }

    function prepare(change) {
      const { destination, previous, bytes, marker, markerType, type } = change;
      // Check again immediately before opening the output stream in case an
      // editor changed the file since the profile was inspected.
      if (fileType(chrome, (file) => file.isDirectory()) !== "expected") {
        throw new Error("Profile chrome directory changed during installation");
      }
      if (type === "missing") {
        const output = Cc["@mozilla.org/network/file-output-stream;1"].createInstance(Ci.nsIFileOutputStream);
        const PR_EXCL = 0x80;
        if (markerType === "missing") marker.create(Ci.nsIFile.DIRECTORY_TYPE, FileUtils.PERMS_DIRECTORY);
        try {
          output.init(destination, FileUtils.MODE_WRONLY | FileUtils.MODE_CREATE | PR_EXCL, FileUtils.PERMS_FILE, 0);
        } catch (error) {
          marker.remove(false);
          throw error;
        }
        output.close();
      }
      const stillOwned = () => {
        if (fileType(chrome, file => file.isDirectory()) !== "expected") return false;
        if (previous === null) return reserved(destination, marker);
        return fileType(destination, file => file.isFile()) === "expected" &&
          managedDigest(destination) === previous;
      };
      if (!stillOwned()) throw new Error("Profile stylesheet changed: " + destination.leafName);
      if (previous !== null) {
        change.original = read(destination, (input, binary) => binary.readByteArray(input.available()));
      }
      change.stillOwned = stillOwned;
      change.output = FileUtils.openSafeFileOutputStream(destination);
      stage(change.output, bytes);
    }

    // Finish neither safe stream until both bodies have been staged. A crash
    // between renames leaves a marker for the next verified startup.
    const paired = pairType === "expected" || updates.length > 1;
    if (paired && pairType === "missing") transaction.create(Ci.nsIFile.DIRECTORY_TYPE, FileUtils.PERMS_DIRECTORY);
    try {
      for (const change of updates) prepare(change);
      for (const change of updates) {
        publish(change.output, change.stillOwned);
        change.output = null;
        change.published = true;
      }
    } catch (error) {
      for (const change of updates) change.output?.close();
      for (const { published, destination, next, original } of updates) {
        if (!published || !original) continue;
        // Never roll back over another writer's changes.
        const unchanged = () => fileType(chrome, item => item.isDirectory()) === "expected" &&
          fileType(destination, item => item.isFile()) === "expected" && managedDigest(destination) === next;
        if (!unchanged()) continue;
        const rollback = FileUtils.openSafeFileOutputStream(destination);
        try {
          stage(rollback, original);
          publish(rollback, unchanged);
        } catch (failure) {
          rollback.close();
          throw new Error("Incomplete stylesheet transaction. Retry on next startup: " + failure);
        }
      }
      throw error;
    }
    for (const { previous, marker } of updates) {
      if (previous === null) marker.remove(false);
    }
    if (paired) transaction.remove(false);
    Services.startup.quit(Ci.nsIAppStartup.eForceQuit | Ci.nsIAppStartup.eRestart);
  } catch (error) {
    warn("Could not install stylesheets: " + error);
  }
}
