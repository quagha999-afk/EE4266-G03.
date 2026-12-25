"""Wrapper chay nhanh 1 luot E1 bang script chuan F8 `run_exp.py`."""

import sys

from run_exp import main as run_exp_main

if __name__ == "__main__":
    # Neu nguoi dung khong truyen --exp thi mac dinh chay E1
    extra = sys.argv[1:]
    if "--exp" not in extra:
        extra = ["--exp", "E1"] + extra
    run_exp_main(extra)
