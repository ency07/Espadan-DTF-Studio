import numpy as np

class PatternLibrary:
    @staticmethod
    def dot(x, y):
        
        return (np.sin(x) + np.cos(y)) / 2.0

    @staticmethod
    def line(x, y):
        
        return np.sin(x)

    @staticmethod
    def wave(x, y):
        # Engraving-style lines that undulate along their length.
        return np.sin(x + 1.2 * np.sin(y / 4.0))

    @staticmethod
    def square(x, y):
        
        return np.sin(x / np.sqrt(2)) * np.cos(y / np.sqrt(2))

    @staticmethod
    def cross(x, y):
       
        return np.maximum(np.sin(x), np.cos(y))

    @staticmethod
    def diamond(x, y):
        
        return np.abs(np.sin(x / 2)) + np.abs(np.cos(y / 2)) - 1.0

    @staticmethod
    def euclidean(x, y):
        
        return np.sqrt(np.sin(x / 2) ** 2 + np.cos(y / 2) ** 2) * np.sqrt(2) - 1

    @staticmethod
    def ellipse(x, y):
        
        return np.sqrt(np.sin(x / 2) ** 2 + (np.cos(y / 2) * 0.5) ** 2) * 2 / np.sqrt(1.25) - 1
