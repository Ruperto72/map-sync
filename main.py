import logger
from tray import TrayApp


def main() -> None:
    logger.setup()
    logger.info("map-sync started")
    TrayApp().run()


if __name__ == "__main__":
    main()
