"""Which real part every passive is: KiCad standard symbol, standard footprint, LCSC number.

R and C are JLC basic parts (no extended-part fee) in 0603, the size used on our other boards.
Only capacitors wired to BGA balls (SoC, RAM, eMMC) are 0402, so they fit under the BGA.
Three precision resistors exist only as extended parts: 1.62k, 2.49k, 6.04k.
"""

R0603 = {
    '0': 'C21189', '2.2': 'C22939', '22': 'C23345', '33': 'C23140', '49.9': 'C23185', '100': 'C22775',
    '120': 'C22787', '200': 'C8218', '240': 'C23350', '470': 'C23179', '1k': 'C21190', '2k': 'C22975',
    '2.2k': 'C4190', '3.6k': 'C22980', '4.7k': 'C23162', '5.1k': 'C23186', '6.2k': 'C4260', '6.8k': 'C23212',
    '10k': 'C25804', '15k': 'C22809', '18k': 'C25810', '27k': 'C22967', '47k': 'C25819', '51k': 'C23196',
    '68k': 'C23231', '100k': 'C25803', '110k': 'C25805', '120k': 'C25808', '220k': 'C22961', '1M': 'C22935',
    # extended, 1 %
    '1.62k': 'C2933153', '2.49k': 'C2930072', '6.04k': 'C25977',
}
C0603 = {
    '18p': 'C1647', '22p': 'C1653', '100p': 'C14858', '1n': 'C1588', '10n': 'C57112', '100n': 'C14663',
    '1u': 'C15849', '2.2u': 'C23630', '4.7u': 'C19666', '10u': 'C19702',
}
C0402 = {'100n': 'C1525', '1u': 'C52923'}
C0805 = {'22u': 'C45783'}
BGA = {'U1', 'U2', 'U5'}

OTHER = {
    # kind, value: (symbol, footprint, LCSC, value shown)
    ('L63', '3.3u'): ('Device:L', 'NAS:IND-SMD_L7.0-W6.6', 'C167219', '3.3u FXL0630'),
    ('L42', '470n'): ('Device:L', 'NAS:IND-SMD_L4.4-W4.2', 'C167200', '470n FXL0420'),
    ('L42', '2.2u'): ('Device:L', 'NAS:IND-SMD_L4.4-W4.2', 'C167206', '2.2u FXL0420'),
    ('FB', '120R'): ('Device:FerriteBead', 'Inductor_SMD:L_0603_1608Metric', 'C14709', '120R 2A'),
    ('TVS', 'SMBJ12A'): ('Device:D_Zener', 'Diode_SMD:D_SMB', 'C19077565', 'SMBJ12A'),
    ('CP', '470u/25V'): ('Device:C_Polarized', 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', 'C106735', '470u 25V'),
}


def passive(kind, val, ic_ref):
    """-> (lib_id, footprint, lcsc, value)"""
    if kind == 'R':
        return 'Device:R', 'Resistor_SMD:R_0603_1608Metric', R0603[val], val
    if kind == 'C':
        if val in C0805:
            return 'Device:C', 'Capacitor_SMD:C_0805_2012Metric', C0805[val], val
        if ic_ref in BGA and val in C0402:
            return 'Device:C', 'Capacitor_SMD:C_0402_1005Metric', C0402[val], val
        return 'Device:C', 'Capacitor_SMD:C_0603_1608Metric', C0603[val], val
    return OTHER[(kind, val)]
