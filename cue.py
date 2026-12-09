
from uuid import uuid4
from openpyxl.cell import Cell

from config import DEBUG_MODE

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from show import Show

class Cue:
    def __init__(self, description: str, commands: list[dict], index: float = -1.0, notes: str = "", uuid: str = ""):
        self.description: str = description
        self.index: float = index
        self.commands: list[dict] = commands
        self.notes: str = notes
        self.uuid: str = uuid if uuid else str(uuid4())
        self.show: "Show" | None = None

    @classmethod
    def deserialize(cls, serialized: dict):
        return cls(
            serialized["description"],
            serialized["commands"],
            index=serialized["index"],
            notes=serialized["notes"],
            uuid=serialized["uuid"]
        )

    def serialize(self) -> dict:
        return {
            "description": self.description,
            "commands": self.commands,
            "index": self.index,
            "notes": self.notes,
            "uuid": self.uuid
        }

    def get_commands(self, subsystem: str, action: str) -> list[dict]:
        out: list[dict] = []
        for command in self.commands:
            if command["subsystem"] == subsystem and command["action"] == action:
                out.append(command)
        return out

    @classmethod
    def parse_from_spreadsheet(cls, row: tuple[Cell]):
        cue = cls(row[3].value, [], index=row[0].value, notes=row[8].value if row[8].value else "")

        if (row[7].value and not row[7].value.startswith("#CONT'D")) or (not row[7].value): # if we don't explicity want to continue an audio file,
            cue.commands.append({"subsystem": "audio", "action": "stop", "fade_out": "1250"}) # we stop it.
        # the fade out takes 1.25s and is blocking, so we want to make sure we don't put it between stage lights and the backdrop, for example.
        # therefore we do it right now before anything else.

        if isinstance(row[4].value, str):
            enable_channels: list[str] = []
            for term in row[4].value.strip().split():
                if not term.startswith("-"):
                    enable_channels.append(term)
            if enable_channels:
                cue.commands.append({"subsystem": "mixer", "action": "enable_channels", "channels": " ".join(enable_channels)})

            disable_channels: list[str] = []
            for term in row[4].value.strip().split():
                if term.startswith("-"):
                    disable_channels.append(term.removeprefix("-"))
            if disable_channels:
                cue.commands.append({"subsystem": "mixer", "action": "disable_channels", "channels": " ".join(disable_channels)})

        if isinstance(row[5].value, str):
            if row[5].value.strip().startswith("PB#"):
                if "-" in row[5].value.strip().split()[0]:
                    cue.commands.append({"subsystem": "lights", "action": "switch_playback", "playback": row[5].value.strip().split()[0].removeprefix("PB#").split("-")[0]})
                    cue.commands.append({"subsystem": "lights", "action": "jump_to_cue", "cue": row[5].value.strip().split()[0].split("-")[1]})
                else:
                    cue.commands.append({"subsystem": "lights", "action": "switch_playback", "playback": row[5].value.strip().split()[0].removeprefix("PB#")})
            elif row[5].value.strip().startswith("#BO"):
                cue.commands.append({"subsystem": "lights", "action": "jump_to_cue", "cue": "0.1"})
            elif row[5].value.strip().startswith("#"):
                cue.commands.append({"subsystem": "lights", "action": "jump_to_cue", "cue": row[5].value.strip().split()[0].removeprefix("#")})

        if isinstance(row[6].value, str):
            if row[6].value.startswith("#BO"):
                cue.commands.append({"subsystem": "scenery", "action": "enter_scenery_blackout"})
            elif row[6].value.startswith("V#"):
                cue.commands.append({"subsystem": "scenery", "action": "change_backdrop_to_video", "index": row[6].value.strip().split()[0].removeprefix("V#")})
            elif row[6].value.startswith("#"):
                cue.commands.append({"subsystem": "scenery", "action": "change_backdrop_to_image", "index": row[6].value.strip().split()[0].removeprefix("#")})

        if isinstance(row[7].value, str):
            if not row[7].value.startswith("#CONT'D"): # if we're not continuing a previous sound,
                if row[7].value.startswith("#"): # if we're requesting another sound,
                    cue.commands.append({"subsystem": "audio", "action": "play", "index": row[7].value.strip().split()[0].removeprefix("#")}) # we play it.
                if row[7].value.startswith("L#"): # if we're requesting another sound but looping this time,
                    cue.commands.append({"subsystem": "audio", "action": "play", "index": row[7].value.strip().split()[0].removeprefix("L#"), "loops": -1}) # we play it (but looping).

                if (row[7].value.startswith("#") or row[7].value.startswith("L#")) and row[7].value.split()[1] == "#<":
                    cue.commands[-1]["fade_in"] = "500"

        for command in cue.commands: # add UUIDs for frontend manipulation
            command["id"] = str(uuid4())

        return cue

    def call(self):
        if not self.show:
            print("!!! CUE WITHOUT A SHOW REFERENCE")
            return
        
        if DEBUG_MODE:
            print(f"Cue {int(self.index) if self.index.is_integer() else self.index} \"{self.description}\" triggered ({self.uuid})")

        for command in self.commands:
            if DEBUG_MODE:
                print(f"Running command {command}")

            match command["subsystem"]:
                case "mixer":
                    self.show.mixer_subsystem.run_command(command)
                case "lights":
                    self.show.lighting_subsystem.run_command(command)
                case "audio":
                    self.show.audio_subsystem.run_command(command)
                case "scenery":
                    self.show.scenery_subsystem.run_command(command)
                case other:
                    print(f"Unknown subsystem {other} in command")

        if DEBUG_MODE:
            print(f"Cue execution completed")

    def __str__(self) -> str:
        return f"Cue {int(self.index) if self.index.is_integer() else self.index} \"{self.description}\" ({self.uuid})"