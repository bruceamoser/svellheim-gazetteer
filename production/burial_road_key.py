"""Numbered locations on the overhead burial ground painting, measured from top left."""
import re


LANDMARKS = ((.679, .698), (.355, .581), (.104, .872), (.813, .825), (.966, .743))


def map_entries(manuscript):
    ground = manuscript.split("#### The ground", 1)[1].split("#### The creatures", 1)[0]
    sites = re.findall(r"^\*\*(\d+)\. (.+?)\.\*\* (.+)$", ground, re.M)
    if [int(number) for number, _, _ in sites] != list(range(1, len(LANDMARKS) + 1)):
        raise ValueError("Burial road map pins and manuscript key differ")
    return [(x, y, title, desc) for (x, y), (_, title, desc) in zip(LANDMARKS, sites)]
