"""Encode ngspice wrdata vector names, including differential voltages, as one CSV record."""
import csv,io
def header(text):
    buf=io.StringIO(newline='');csv.writer(buf,lineterminator='\n').writerow(text.split());return buf.getvalue()
