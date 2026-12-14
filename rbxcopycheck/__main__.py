"""진입점. 인자에 따라 메인 앱 또는 웹뷰 자식 프로세스로 동작한다."""
import sys


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) >= 5 and argv[1] == "--webview":
        from .webview.browser import webview_main
        webview_main(argv[2], int(argv[3]), argv[4], *argv[5:])
    elif len(argv) >= 5 and argv[1] == "--webview-video":
        from .webview.video_page import webview_video_main
        webview_video_main(int(argv[2]), argv[3], argv[4])
    else:
        from .ui.app import App
        App().mainloop()


if __name__ == "__main__":
    main()
