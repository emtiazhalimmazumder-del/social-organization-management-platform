"""Latitude and longitude of each district town.

The weather service often matches a district name to the wrong place (even in another
country), so district forecasts are requested by coordinates.
"""

DISTRICT_COORDINATES = {
    "Bagerhat": (22.65, 89.79), "Bandarban": (22.20, 92.22), "Barguna": (22.15, 90.12),
    "Barishal": (22.70, 90.37), "Bhola": (22.69, 90.65), "Bogura": (24.85, 89.37),
    "Brahmanbaria": (23.96, 91.11), "Chandpur": (23.23, 90.67), "Chapainawabganj": (24.60, 88.27),
    "Chattogram": (22.36, 91.78), "Chuadanga": (23.64, 88.85), "Cox's Bazar": (21.44, 91.98),
    "Cumilla": (23.46, 91.18), "Dhaka": (23.81, 90.41), "Dinajpur": (25.63, 88.64),
    "Faridpur": (23.61, 89.84), "Feni": (23.02, 91.40), "Gaibandha": (25.33, 89.54),
    "Gazipur": (24.00, 90.42), "Gopalganj": (23.01, 89.83), "Habiganj": (24.38, 91.42),
    "Jamalpur": (24.94, 89.94), "Jashore": (23.17, 89.21), "Jhalokati": (22.64, 90.20),
    "Jhenaidah": (23.54, 89.17), "Joypurhat": (25.10, 89.02), "Khagrachhari": (23.12, 91.98),
    "Khulna": (22.82, 89.55), "Kishoreganj": (24.44, 90.78), "Kurigram": (25.81, 89.64),
    "Kushtia": (23.90, 89.12), "Lakshmipur": (22.94, 90.83), "Lalmonirhat": (25.92, 89.45),
    "Madaripur": (23.17, 90.20), "Magura": (23.49, 89.42), "Manikganj": (23.86, 90.00),
    "Meherpur": (23.76, 88.63), "Moulvibazar": (24.48, 91.78), "Munshiganj": (23.54, 90.53),
    "Mymensingh": (24.75, 90.41), "Naogaon": (24.80, 88.94), "Narail": (23.17, 89.50),
    "Narayanganj": (23.62, 90.50), "Narsingdi": (23.92, 90.72), "Natore": (24.42, 88.99),
    "Netrokona": (24.88, 90.73), "Nilphamari": (25.93, 88.86), "Noakhali": (22.87, 91.10),
    "Pabna": (24.00, 89.24), "Panchagarh": (26.33, 88.55), "Patuakhali": (22.36, 90.33),
    "Pirojpur": (22.58, 89.97), "Rajbari": (23.76, 89.64), "Rajshahi": (24.37, 88.60),
    "Rangamati": (22.65, 92.18), "Rangpur": (25.74, 89.25), "Satkhira": (22.72, 89.07),
    "Shariatpur": (23.21, 90.35), "Sherpur": (25.02, 90.02), "Sirajganj": (24.45, 89.70),
    "Sunamganj": (25.07, 91.40), "Sylhet": (24.89, 91.87), "Tangail": (24.25, 89.92),
    "Thakurgaon": (26.03, 88.46),
}
