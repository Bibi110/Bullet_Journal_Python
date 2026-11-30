from entry import Entry
class Note(Entry):
    def format_entry(self) -> str:
        return "- "+self.name