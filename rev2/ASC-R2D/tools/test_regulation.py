"""Regression controls for high and low excursions on the opposite load edge."""
from system_models.regulation import INTERVALS, passes_normal


def main():
    good=[dict(interval=i,min_V=4.90,max_V=5.10,outside_us=0.) for i in INTERVALS]
    assert passes_normal(good)
    for i,key,value in ((0,"max_V",5.101),(2,"min_V",4.899),(1,"outside_us",.01),(1,"min_V",float("nan"))):
        bad=[dict(row) for row in good];bad[i][key]=value
        assert not passes_normal(bad)
    assert not passes_normal(good[:2])
    print("Both edge polarities, dwell, nonfinite and missing intervals checked.")


if __name__=="__main__":main()

