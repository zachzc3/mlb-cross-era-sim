"""Franchise colours and league names.

Franchise ids are the Lahman Baseball Database's franchID (Teams.csv / TeamsFranchises.csv);
names by season come from Lahman's Teams.csv. Colours are the clubs' usual primary and secondary
colours (no logos are used anywhere on the site).
"""

# franchID: (colour, second colour, short name used in lists)
ACTIVE = {
    'ANA': ('#ba0021', '#003263', 'Angels'),
    'ARI': ('#a71930', '#e3d4ad', 'Diamondbacks'),
    'ATL': ('#13274f', '#ce1141', 'Braves'),
    'BAL': ('#df4601', '#000000', 'Orioles'),
    'BOS': ('#bd3039', '#0c2340', 'Red Sox'),
    'CHC': ('#0e3386', '#cc3433', 'Cubs'),
    'CHW': ('#27251f', '#c4ced4', 'White Sox'),
    'CIN': ('#c6011f', '#000000', 'Reds'),
    'CLE': ('#00385d', '#e50022', 'Guardians'),
    'COL': ('#33006f', '#c4ced4', 'Rockies'),
    'DET': ('#0c2340', '#fa4616', 'Tigers'),
    'FLA': ('#00a3e0', '#ef3340', 'Marlins'),
    'HOU': ('#002d62', '#eb6e1f', 'Astros'),
    'KCR': ('#004687', '#bd9b60', 'Royals'),
    'LAD': ('#005a9c', '#ef3e42', 'Dodgers'),
    'MIL': ('#12284b', '#ffc52f', 'Brewers'),
    'MIN': ('#002b5c', '#d31145', 'Twins'),
    'NYM': ('#002d72', '#ff5910', 'Mets'),
    'NYY': ('#0c2340', '#c4ced3', 'Yankees'),
    'OAK': ('#003831', '#efb21e', 'Athletics'),
    'PHI': ('#e81828', '#002d72', 'Phillies'),
    'PIT': ('#27251f', '#fdb827', 'Pirates'),
    'SDP': ('#2f241d', '#ffc425', 'Padres'),
    'SEA': ('#0c2c56', '#005c5c', 'Mariners'),
    'SFG': ('#fd5a1e', '#27251f', 'Giants'),
    'STL': ('#c41e3a', '#0c2340', 'Cardinals'),
    'TBD': ('#092c5c', '#8fbce6', 'Rays'),
    'TEX': ('#003278', '#c0111f', 'Rangers'),
    'TOR': ('#134a8e', '#1d2d5c', 'Blue Jays'),
    'WSN': ('#ab0003', '#14225a', 'Nationals'),
}

# A few Negro Leagues clubs with well-known colours; the rest get a neutral grey.
NEGRO_COLOURS = {
    'KCM': ('#1d3f8f', '#c8102e'),   # Kansas City Monarchs
    'HG': ('#3a3a3a', '#b8975a'),    # Homestead Grays
    'PC': ('#0b3d2e', '#d4a017'),    # Pittsburgh Crawfords
    'NE': ('#1b2a4a', '#c8102e'),    # Newark Eagles
    'CAG': ('#7a1f2b', '#d9d9d9'),   # Chicago American Giants
    'BBB': ('#202020', '#e0a526'),   # Birmingham Black Barons
    'BEG': ('#13294b', '#c69214'),   # Baltimore Elite Giants
    'NYC': ('#14213d', '#fca311'),   # New York Cubans
    'MRS': ('#00205b', '#c8102e'),   # Memphis Red Sox
    'HIL': ('#4b2e83', '#b7a57a'),   # Hilldale
}

LEAGUES = {
    'NL': 'National League', 'AL': 'American League', 'AA': 'American Association', 'UA': 'Union Association',
    'PL': "Players' League", 'FL': 'Federal League', 'NNL': 'Negro National League (I)', 'ECL': 'Eastern Colored League',
    'ANL': 'American Negro League', 'NSL': 'Negro Southern League', 'EWL': 'East-West League',
    'NN2': 'Negro National League (II)', 'NAL': 'Negro American League', 'IND': 'Independent (Negro Leagues)',
}
MLB_LEAGUES = {'NL', 'AL', 'AA', 'UA', 'PL', 'FL'}
SHORT = {'NN2': 'NNL', 'NNL': 'NNL', 'IND': 'Ind.'}  # league labels on the page

# Lahman SeriesPost rounds -> how a team that lost there finished
ROUNDS = {
    'WS': 'World Series', 'CS': 'Championship series', 'NWS': 'Negro World Series',
    'NNC': 'NNL championship series', 'NSC': 'NSL championship series', 'NLC': 'NNL championship series',
    'ALC': 'NAL championship series', 'NLP1': 'NNL playoff', 'NLP2': 'NNL playoff',
    'ALCS': 'ALCS', 'NLCS': 'NLCS', 'AEDIV': 'AL division series', 'AWDIV': 'AL division series',
    'NEDIV': 'NL division series', 'NWDIV': 'NL division series', 'ALDS1': 'ALDS', 'ALDS2': 'ALDS',
    'NLDS1': 'NLDS', 'NLDS2': 'NLDS', 'ALWC': 'AL Wild Card Game', 'NLWC': 'NL Wild Card Game',
    'ALWC1': 'AL Wild Card Series', 'ALWC2': 'AL Wild Card Series', 'ALWC3': 'AL Wild Card Series', 'ALWC4': 'AL Wild Card Series',
    'NLWC1': 'NL Wild Card Series', 'NLWC2': 'NL Wild Card Series', 'NLWC3': 'NL Wild Card Series', 'NLWC4': 'NL Wild Card Series',
}
# order within a season, so a team's last series is the one it went out in
ROUND_ORDER = {'ALWC': 1, 'NLWC': 1, 'ALWC1': 1, 'ALWC2': 1, 'ALWC3': 1, 'ALWC4': 1, 'NLWC1': 1, 'NLWC2': 1, 'NLWC3': 1, 'NLWC4': 1,
               'NLP1': 1, 'NLP2': 1, 'AEDIV': 2, 'AWDIV': 2, 'NEDIV': 2, 'NWDIV': 2, 'ALDS1': 2, 'ALDS2': 2, 'NLDS1': 2, 'NLDS2': 2,
               'ALCS': 3, 'NLCS': 3, 'NNC': 3, 'NSC': 3, 'NLC': 3, 'ALC': 3, 'CS': 4, 'WS': 4, 'NWS': 4}
