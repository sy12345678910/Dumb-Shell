import multiprocessing

from dumb_core import core_endpoint
from dumb_db import db_endpoint
from dumb_ui import ui_endpoint


def main():
    process1 = multiprocessing.Process(target=db_endpoint.main)
    process2 = multiprocessing.Process(target=core_endpoint.main)
    process3 = multiprocessing.Process(target=ui_endpoint.main)
    
    process1.start()
    process2.start()
    process3.start()
    
    process1.join()
    process2.join()
    process3.join()
    
if __name__ == "__main__":
    main()