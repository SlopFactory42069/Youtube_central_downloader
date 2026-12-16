
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput


class DownloaderApp(App):

    def build(self):
        layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        layout.add_widget(Label(
            text="YouTube Central Downloader",
            font_size="24sp",
            size_hint_y=0.2
        ))

        self.url = TextInput(
            hint_text="Paste YouTube URL here",
            multiline=False,
            size_hint_y=0.12
        )

        layout.add_widget(self.url)

        self.status = Label(
            text="Ready",
            size_hint_y=0.2
        )

        layout.add_widget(self.status)

        button = Button(
            text="Test Application",
            size_hint_y=0.15
        )

        button.bind(on_press=self.test)

        layout.add_widget(button)

        return layout

    def test(self, instance):
        self.status.text = "Application is working!"


if __name__ == "__main__":
    DownloaderApp().run()
