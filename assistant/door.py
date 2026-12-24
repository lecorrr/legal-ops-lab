"""Leads from a file to the model on this computer. Ollama listens on 127.0.0.1, where containers do
not get. This one container stands in the computer's own network and hands on what comes through
the file. No port has to be opened for it."""

import socket
from contextlib import suppress
from pathlib import Path
from threading import Thread

DOOR = Path("/run/door/model.sock")
MODEL = ("127.0.0.1", 11434)


def open_door(door: Path, model: tuple[str, int]) -> None:
    door.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(door))
        listener.listen()
        while True:
            visitor, _ = listener.accept()
            Thread(target=_lead_on, args=(visitor, model), daemon=True).start()


def _lead_on(visitor: socket.socket, model: tuple[str, int]) -> None:
    try:
        host = socket.create_connection(model, timeout=10)
    except OSError as error:
        print(f"Nobody answers at {model[0]}:{model[1]}: {error}", flush=True)
        visitor.close()
        return
    host.settimeout(None)
    with visitor, host:
        back = Thread(target=_copy, args=(host, visitor), daemon=True)
        back.start()
        _copy(visitor, host)
        back.join()


def _copy(source: socket.socket, target: socket.socket) -> None:
    with suppress(OSError):
        while data := source.recv(65536):
            target.sendall(data)
    with suppress(OSError):
        target.shutdown(socket.SHUT_WR)


if __name__ == "__main__":
    print(f"{DOOR} leads to {MODEL[0]}:{MODEL[1]}", flush=True)
    open_door(DOOR, MODEL)
